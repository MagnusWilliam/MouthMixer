"""Build a Pet (Roblox game 4): the soundtrack, stings and one-shots from requests/BuildAPet.md and the pipeline's
SFX list (RobloxGamePipeline docs/hq/BuildAPet_SFX_list.md). Its own sound, kept apart from the other games: F major,
marimba + pizzicato + a plucky synth + finger snaps for the booth, a disco strut (four-on-the-floor, open hats, an
octave bass, brass stabs) for the runway. Every jingle is built on the Pet Studio hook's head (C A C D C, "ta-da").
- musicBuild (Pet Studio), musicLobby (Waiting Room), musicRunway (Catwalk): seamless loops at -14 LUFS.
- musicRunway_<family>: one runway strut per theme family (glam, western, space, spooky, royal, pirate, rock, cute =
  musicRunway), 118-124 BPM, about 30 s, seamless, -14 LUFS; the game maps each round's theme to a family.
- reveal, walkStart, podium, rankUp, goal, drumroll, fade: stings at the SFX list's lengths (music ducks briefly);
  reveal_long, podium_long, rankUp_long, goal_long at the music brief's longer lengths, for the user to pick.
- click, place, remove, palette, dice, undo, locked, coin, grab, star (+ star_1..star_5 rising), trick: dry one-shots,
  synthesized here in mono, starting on their first sample.
Every file is saved stereo 44.1 kHz (.ogg, plus a 16-bit WAV in preview/), written to a temp name and then renamed.
Renders through tools/cozy_music.py into listening/build-a-pet/ (.ogg, .mid for the music, info.json, index.html).
Usage: python tools/build_a_pet_audio.py [out folder]
"""
import html
import json
import os
import sys
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cozy_music as C  # noqa: E402
from cozy_music import at, chords, melody  # noqa: E402
from goo_lab_music import _pan, hz  # noqa: E402

from mouthmixer.arrange.render import write_audio  # noqa: E402

SR = C.SR
ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
OUT = Path(ARGS[0]) if ARGS else Path(__file__).resolve().parents[1] / "listening" / "build-a-pet"
# --only=name,name renders just those files and updates their rows in the folder's info.json / index.html
ONLY = next((set(a[7:].split(",")) for a in sys.argv[1:] if a.startswith("--only=")), None)
LUFS = -14.0  # the game master
C.TONES.update({"Bb": [10, 2, 5], "Gm": [7, 10, 2], "C7": [0, 4, 7, 10], "F7": [5, 9, 0, 3], "Bb7": [10, 2, 5, 8],
                "Dm7": [2, 5, 9, 0]})
C.ROOT.update({"Bb": 10, "Gm": 7, "C7": 0, "F7": 5, "Bb7": 10, "Dm7": 2})
# the themed runways' chords (power chords are root + fifth)
C.TONES.update({"Am7": [9, 0, 4, 7], "Fmaj7": [5, 9, 0, 4], "Em": [4, 7, 11], "Cmaj7": [0, 4, 7, 11], "D": [2, 6, 9],
                "Bm": [11, 2, 6], "A": [9, 1, 4], "A7": [9, 1, 4, 7], "E5": [4, 11], "G5": [7, 2], "A5": [9, 4],
                "C5": [0, 7], "D5": [2, 9]})
C.ROOT.update({"Am7": 9, "Fmaj7": 5, "Em": 4, "Cmaj7": 0, "D": 2, "Bm": 11, "A": 9, "A7": 9, "E5": 4, "G5": 7,
               "A5": 9, "C5": 0, "D5": 2})

# ---- Pet Studio: the hook (F major, 116 BPM). A = the hook twice (the second time climbing), B = longer notes.
HOOK_A = [
    (0, .5, 72), (.5, .5, 69), (1, .5, 72), (1.5, .25, 74), (1.75, .25, 72), (2, 1, 69), (3.5, .5, 65),
    (4, .5, 70), (4.5, .5, 74), (5, .5, 77), (5.5, .5, 74), (6, 1.5, 72), (7.5, .5, 70),
    (8, .5, 69), (8.5, .5, 70), (9, .5, 72), (9.5, .5, 70), (10, .5, 67), (10.5, .5, 69), (11, 1, 70),
    (12, 1.5, 69), (13.5, .5, 67), (14, 1.5, 65), (15.5, .5, 72),
    (16, .5, 72), (16.5, .5, 69), (17, .5, 72), (17.5, .25, 74), (17.75, .25, 72), (18, 1, 69), (19.5, .5, 65),
    (20, .5, 70), (20.5, .5, 74), (21, .5, 77), (21.5, .5, 79), (22, 1.5, 81), (23.5, .5, 79),
    (24, .5, 77), (24.5, .5, 76), (25, .5, 74), (25.5, .5, 72), (26, .5, 70), (26.5, .5, 69), (27, 1, 67),
    (28, .5, 69), (28.5, .5, 70), (29, .5, 72), (29.5, .5, 74), (30, 1, 76), (31, 1, 72),
]
CH_A = ["F", "Bb", "Gm C", "F", "F", "Bb", "Dm C", "Bb C7"]
HOOK_B = [
    (0, 1, 74), (1, .5, 72), (1.5, .5, 70), (2, 2, 74),
    (4, 1, 76), (5, .5, 74), (5.5, .5, 72), (6, 2, 76),
    (8, .5, 76), (8.5, .5, 77), (9, .5, 76), (9.5, .5, 72), (10, 2, 69),
    (12, .5, 74), (12.5, .5, 72), (13, .5, 69), (13.5, .5, 65), (14, 2, 69),
    (16, 1, 70), (17, .5, 69), (17.5, .5, 67), (18, 2, 70),
    (20, 1, 72), (21, .5, 70), (21.5, .5, 69), (22, 2, 72),
    (24, .5, 69), (24.5, .5, 72), (25, .5, 77), (25.5, .5, 76), (26, .5, 74), (26.5, .5, 72), (27, 1, 70),
    (28, .5, 72), (28.5, .5, 74), (29, .5, 76), (29.5, .5, 79), (30, 2, 79),
]
CH_B = ["Bb", "C", "Am", "Dm", "Gm", "C", "F Bb", "C7"]
B_ANSWER = [(2.5, .5, 81), (3, .5, 79), (3.5, .5, 77), (6.5, .5, 84), (7, .5, 81), (7.5, .5, 79),  # glock answers
            (10.5, .5, 77), (11, .5, 76), (11.5, .5, 72), (14.5, .5, 74), (15, .5, 77), (15.5, .5, 81),
            (18.5, .5, 77), (19, .5, 74), (19.5, .5, 70), (22.5, .5, 79), (23, .5, 76), (23.5, .5, 72)]

# ---- Catwalk: a strut in F (122 BPM), a two-bar riff with a blue Ab grace, brass stabs, then a longer-note B
RIFF = [(0, .25, 65), (.5, .25, 68), (.75, .5, 69), (1.5, .5, 72), (2.5, .25, 75), (2.75, .25, 74), (3, .5, 72),
        (4.5, .5, 72), (5, .5, 74), (5.5, .5, 72), (6, 1, 69), (7.5, .5, 65)]
WALK_A = (RIFF + [(b + 8, l, p + 5) for b, l, p in RIFF] + [(b + 16, l, p) for b, l, p in RIFF]
          + [(24, .5, 72), (24.5, .5, 74), (25, .5, 76), (25.5, .5, 79), (26, 1, 77), (27, .5, 76), (27.5, .5, 74),
             (28, 1, 72), (29, .5, 70), (29.5, .5, 69), (30, 1.5, 67)])
WALK_B = [(0, 2, 74), (2, 1, 77), (3, 1, 76), (4, 3, 74), (7, 1, 72), (8, 2, 70), (10, 2, 72), (12, 4, 74),
          (16, .5, 77), (16.5, .5, 76), (17, .5, 74), (17.5, .5, 72), (18, 2, 74),
          (20, .5, 77), (20.5, .5, 79), (21, .5, 81), (21.5, .5, 79), (22, 2, 77),
          (24, 1, 74), (25, 1, 77), (26, 2, 79), (28, .5, 79), (28.5, .5, 77), (29, .5, 76), (29.5, .5, 74),
          (30, 1, 72), (31, 1, 69)]
CH_WA = ["F7", "F7", "Bb7", "Bb7", "F7", "F7", "C", "Bb C7"]
CH_WB = ["Dm7", "Dm7", "Bb", "C", "Dm7", "Dm7", "Bb", "C7"]


def nv(notes, vel=100, shift=0):  # (beat, len, pitch) -> (beat, len, pitch, vel)
    return [(b, l, p + shift, vel) for b, l, p in notes]


def bass_disco(prog, shift=0, vel=96):
    """The runway bass: root and octave on every eighth, a fifth on the and of 4 (a disco bounce)."""
    out = []
    for st, ln, n in C.chords_at(prog):
        r = 36 + (C.ROOT[n] + shift) % 12
        for k in range(int(ln * 2)):
            p = r + 7 if k == 7 else r + 12 * (k % 2)
            out.append((st + k * .5, .3, p, vel - (10 if k % 2 else 0)))
    return out


def bass_bounce(prog, vel=88):
    """The booth bass: root on 1, a skip to the octave on the and of 2, the fifth on 3, a pickup on the and of 4."""
    out = []
    for st, ln, n in C.chords_at(prog):
        r = 36 + C.ROOT[n] % 12
        for k, d, v in ((0, 0, 0), (1.5, 12, -12), (2, 7, -4), (3.5, 12, -16)):
            if k < ln:
                out.append((st + k, .35, r + d, vel + v))
    return out


def pluck_arp(prog, low=72, vel=70):
    """A plucky-synth arpeggio on sixteenths, up and down the chord (the B section's sparkle)."""
    out = []
    for st, ln, n in C.chords_at(prog):
        ps = C.voicing(n, 0, low)
        seq = ps + [ps[0] + 12] + ps[::-1][1:-1]
        for k in range(int(ln * 4)):
            out.append((st + k * .25, .2, seq[k % len(seq)], vel - (12 if k % 2 else 0)))
    return out


def studio_drums(bars, b_section=False):
    """kit:cozy: soft kick on 1 and 3 (and a ghost on the and of 2), a shaker on eighths, a woodblock pickup; claps
    on 2 and 4 in the B section (the A section has finger snaps instead, from snaps())."""
    out = []
    for bar in range(bars):
        o = bar * 4
        out += [(o, .2, 36, 80), (o + 1.5, .2, 36, 50), (o + 2, .2, 36, 72)]
        out += [(o + k * .5, .1, 82, 104 if k % 2 else 80) for k in range(8)]
        if b_section:
            out += [(o + 1, .2, 39, 84), (o + 3, .2, 39, 88)]
        if bar % 4 == 3:
            out += [(o + 3.5, .1, 76, 96), (o + 3.75, .1, 76, 88)]
    return out


def runway_drums(bars):
    """kit:disco: a kick on every beat, the snare on 2 and 4, sixteenth hats with open hats on the off-beats, a
    snare pickup into every 8th bar."""
    out = []
    for bar in range(bars):
        o = bar * 4
        out += [(o + k, .2, 36, 104 if k % 2 == 0 else 96) for k in range(4)]
        out += [(o + 1, .2, 38, 98), (o + 3, .2, 38, 104)]
        out += [(o + k * .25, .1, 42, (70, 48, 0, 52)[k % 4]) for k in range(16) if k % 4 != 2]
        out += [(o + k + .5, .3, 46, 82) for k in range(4)]
        if bar % 8 == 7:
            out += [(o + 3.5, .1, 38, 80), (o + 3.75, .1, 38, 92)]
        if bar % 8 == 0:
            out += [(o, .5, 49, 84)]
    return out


def hand_perc(bars, style):
    """kit:cozy over the disco kit: claps on 2 and 4, a tambourine on the off-beat sixteenths."""
    out = []
    for bar in range(bars):
        o = bar * 4
        out += [(o + 1, .2, 39, 92), (o + 3, .2, 39, 96)]
        if style == "tamb":
            out += [(o + k * .5 + .25, .1, 54, 70) for k in range(8)]
    return out


# ---- sounds made here: f(notes [(start s, length s, pitch, vel)], total s) -> (2, n)
def _place(out, x, t, v, pan=0.0):
    i = int(t * SR)
    m = min(len(x), out.shape[1] - i)
    if m > 0:
        out[:, i:i + m] += _pan(x[:m], pan) * (v / 127)


def _bp(x, lo, hi, order=2):
    return sosfilt(butter(order, [lo, hi], "bandpass", fs=SR, output="sos"), x)


def snaps(ns, total):
    """Finger snaps: a 2 ms crack of noise band-passed at 1.8-5 kHz with a 30 ms decay, over a short 1.5 kHz knock."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(21)
    n = int(0.09 * SR)
    tt = np.arange(n) / SR
    for t, l, p, v in ns:
        crack = _bp(rng.standard_normal(n), 1800, 5000) * np.exp(-tt / 0.03) * np.minimum(1, tt / 0.0015)
        knock = np.sin(2 * np.pi * 1500 * tt) * np.exp(-tt / 0.008) * 0.5
        _place(out, crack * 2.2 + knock, t, v, 0.15)
    return out


def sparkle(ns, total):
    """Sparkles: short high sine pings with a touch of the 3rd partial and a fast decay, spread around."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(31)
    n = int(0.3 * SR)
    tt = np.arange(n) / SR
    for t, l, p, v in ns:
        ph = 2 * np.pi * hz(p) * tt
        x = (np.sin(ph) + 0.2 * np.sin(2.76 * ph)) * np.exp(-tt / 0.06) * np.minimum(1, tt / 0.0008)
        _place(out, x, t, v, rng.uniform(-.6, .6))
    return out


def applause(ns, total):
    """A small crowd clapping and cheering: many hand claps (noise bursts, each a little different) at random times,
    thickening then thinning over the note, and a soft cheer (band-passed noise with a moving vowel formant)."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(41)
    for t, l, p, v in ns:
        k = int(l * 70)
        for j in range(k):
            s = t + l * rng.random() ** 1.3
            n = int(0.05 * SR)
            tt = np.arange(n) / SR
            f0 = rng.uniform(900, 2200)
            x = _bp(rng.standard_normal(n), f0, f0 * 2.2) * np.exp(-tt / rng.uniform(.008, .016))
            age = (s - t) / l
            _place(out, x * (1 - 0.6 * age), s, v * rng.uniform(.4, 1), rng.uniform(-.9, .9))
        n = int(l * SR)
        tt = np.arange(n) / SR
        noise = rng.standard_normal(n)
        # "ooh-aah": two vowel bands trading places 1.3 times a second
        cheer = _bp(noise, 600, 1100) * (0.6 + 0.4 * np.sin(2 * np.pi * 1.3 * tt)) + 0.6 * _bp(noise, 1700, 2600) * (
            0.6 - 0.4 * np.sin(2 * np.pi * 1.3 * tt))
        env = np.minimum(1, tt / 0.15) * np.clip((l - tt) / (l * 0.6), 0, 1)
        out[:, int(t * SR):int(t * SR) + n] += np.stack([cheer * env, np.roll(cheer, 300) * env])[:, :out.shape[1] - int(t * SR)] * 0.25 * (v / 127)
    return out


def snare_roll(ns, total):
    """A real snare roll: even double strokes (R R L L, the second of each pair a touch softer) at a speed that rises
    from 24 to 30 strokes a second, each stroke a stick click, the drum's shell ringing at 190 / 330 Hz and the
    snare wires rattling (band-passed noise); under them the wires' continuous buzz. Loudness swells from soft to
    full over the note (a crescendo on a curve, slow at first), with a little human jitter in time and weight."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(83)
    n = int(0.09 * SR)
    tt = np.arange(n) / SR
    for t, l, p, v in ns:
        swell = lambda x: 0.1 + 0.9 * np.clip(x, 0, 1) ** 1.8  # noqa: E731
        s, k = 0.0, 0
        while s < l:
            w = swell(s / l) * (1 if k % 2 == 0 else 0.86) * rng.uniform(.92, 1.06)
            wires = _bp(rng.standard_normal(n), 2200, 9000) * np.exp(-tt / 0.055)
            shell = (np.sin(2 * np.pi * 190 * tt) + 0.5 * np.sin(2 * np.pi * 330 * tt)) * np.exp(-tt / 0.018)
            click = _bp(rng.standard_normal(n), 3000, 12000) * np.exp(-tt / 0.0012)
            x = 0.9 * wires + 0.55 * shell * (0.5 + 0.5 * w) + 0.5 * click
            _place(out, x * w, max(0.0, t + s + rng.normal(0, 0.0012)), v, 0.12 if (k // 2) % 2 == 0 else -0.12)
            rate = 24 + 6 * (s / l)
            s += 1 / rate
            k += 1
        m = int(l * SR)
        k_ = np.arange(m) / SR / l
        buzz = _bp(rng.standard_normal(m), 2500, 8000) * swell(k_) * 0.28
        i = int(t * SR)
        out[:, i:i + m] += np.stack([buzz, buzz])[:, :out.shape[1] - i] * (v / 127)
    return out


def whoosh(ns, total):
    """A soft whoosh: noise through a band-pass that sweeps up and back down, swelling in and fading out."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(51)
    for t, l, p, v in ns:
        n = int(l * SR)
        tt = np.arange(n) / SR
        k = tt / l
        noise = rng.standard_normal(n)
        y = np.zeros(n)
        for j in range(0, n, 512):  # a moving band, one block at a time
            c = 500 + 3500 * np.sin(np.pi * k[j]) ** 1.5
            y[j:j + 512] = _bp(noise[max(0, j - 2048):j + 512], c * .7, c * 1.4)[-len(y[j:j + 512]):]
        env = np.sin(np.pi * k) ** 1.2
        _place(out, y * env, t, v, 0)
    return out


# ---- the one-shots (mono, synthesized): name -> (function() -> samples, peak dBFS, description)
def _t(seconds):
    return np.arange(int(seconds * SR)) / SR


def _tone(f, seconds, shape="sine"):
    """A tone following the frequency curve f (an array, Hz)."""
    ph = 2 * np.pi * np.cumsum(f) / SR
    if shape == "tri":
        c = (ph / (2 * np.pi)) % 1
        return 1 - 4 * np.abs(c - 0.5)
    return np.sin(ph)


def sfx_click():
    t = _t(0.09)
    f = 1250 - 350 * np.minimum(1, t / 0.02)
    x = _tone(f, 0.09) * np.exp(-t / 0.014)
    x += 0.35 * _bp(np.random.default_rng(1).standard_normal(len(t)), 2500, 7000) * np.exp(-t / 0.003)
    return x


def sfx_place():
    t = _t(0.3)
    f = 280 + 380 * (1 - np.exp(-t / 0.035)) + 25 * np.sin(2 * np.pi * 22 * t) * np.exp(-t / 0.08)
    x = _tone(f, 0.3) + 0.3 * _tone(2 * f, 0.3) + 0.12 * _tone(3 * f, 0.3)
    x *= np.minimum(1, t / 0.004) * np.exp(-t / 0.075)
    x += 0.5 * _bp(np.random.default_rng(2).standard_normal(len(t)), 800, 3000) * np.exp(-t / 0.004)
    return x


def sfx_remove():
    t = _t(0.2)
    f = 650 - 380 * (1 - np.exp(-t / 0.05))
    x = (_tone(f, 0.2) + 0.25 * _tone(2 * f, 0.2)) * np.minimum(1, t / 0.03) ** 2 * np.clip((0.2 - t) / 0.12, 0, 1)
    return x


def sfx_palette():
    t = _t(0.32)
    rng = np.random.default_rng(3)
    noise = rng.standard_normal(len(t))
    y = np.zeros(len(t))
    for j in range(0, len(t), 256):
        c = 1200 + 4500 * min(1, (j / SR) / 0.18)
        seg = _bp(noise[max(0, j - 1024):j + 256], c * .6, min(c * 1.6, 18000))
        y[j:j + 256] = seg[-len(y[j:j + 256]):]
    swish = y * np.sin(np.pi * np.clip(t / 0.22, 0, 1)) ** 1.5
    splat_t = np.maximum(0, t - 0.17)
    splat = sosfilt(butter(2, 900, "lowpass", fs=SR, output="sos"), rng.standard_normal(len(t)))
    splat = splat * (t >= 0.17) * np.exp(-splat_t / 0.035) * 3
    blob = np.sin(2 * np.pi * (180 + 120 * np.exp(-splat_t / 0.02)) * splat_t) * (t >= 0.17) * np.exp(-splat_t / 0.04)
    return swish + splat + 0.6 * blob


def sfx_dice():
    """Plastic dice rattling in a cup and tumbling out: wooden-plastic ticks, closer and quieter as they settle."""
    total = 0.45
    x = np.zeros(int(total * SR))
    rng = np.random.default_rng(4)
    times = [0, .035, .06, .1, .13, .17, .23, .26, .31, .35, .37]
    for k, s in enumerate(times):
        n = int(0.03 * SR)
        tt = np.arange(n) / SR
        f1, f2 = rng.uniform(1800, 2600), rng.uniform(3300, 4800)
        tick = (np.sin(2 * np.pi * f1 * tt) + 0.6 * np.sin(2 * np.pi * f2 * tt)) * np.exp(-tt / 0.005)
        tick += 0.6 * _bp(rng.standard_normal(n), 2000, 8000) * np.exp(-tt / 0.002)
        i = int(s * SR)
        m = min(n, len(x) - i)
        x[i:i + m] += tick[:m] * (1 - 0.5 * k / len(times)) * rng.uniform(.6, 1)
    return x


def sfx_undo():
    t = _t(0.2)
    x = np.zeros(len(t))
    for s, f0 in ((0, 880), (0.08, 660)):
        tt = np.maximum(0, t - s)
        f = f0 - 220 * np.minimum(1, tt / 0.07)
        x += _tone(f, 0.2, "tri") * (t >= s) * np.exp(-tt / 0.03) * np.minimum(1, tt / 0.002)
    return sosfilt(butter(2, 3500, "lowpass", fs=SR, output="sos"), x)


def sfx_locked():
    """A gentle "nope": two soft rounded notes a minor third down (A4, F#4), each with a little dip."""
    t = _t(0.3)
    x = np.zeros(len(t))
    for s, p in ((0, 69), (0.13, 66)):
        tt = np.maximum(0, t - s)
        f = hz(p) * (1 - 0.02 * np.minimum(1, tt / 0.1))
        tone = _tone(f, 0.3, "tri") + 0.3 * np.sin(2 * np.pi * np.cumsum(2 * f) / SR)
        x += tone * (t >= s) * np.minimum(1, tt / 0.006) * np.exp(-tt / 0.06)
    return sosfilt(butter(2, 2200, "lowpass", fs=SR, output="sos"), x)


def _bell(f, seconds, decay):
    """A small metal bell: FM, the modulator at 2.76x the carrier, the brightness falling as it rings."""
    t = _t(seconds)
    idx = 2.2 * np.exp(-t / (decay * 0.5))
    return np.sin(2 * np.pi * f * t + idx * np.sin(2 * np.pi * f * 2.76 * t)) * np.exp(-t / decay)


def sfx_coin():
    """A coin clink: two little metal hits (a bright FM bell) 50 ms apart, the second higher, landing on C7."""
    x = np.zeros(int(0.3 * SR))
    for s, f, v in ((0, hz(93), .7), (0.05, hz(96), 1)):
        b = _bell(f, 0.3 - s, 0.07)
        i = int(s * SR)
        x[i:i + len(b)] += b * v
    return x


def sfx_grab():
    """A hunt piece flying into the tray: a soft rising whoosh under a quick F major sparkle run (F6 A6 C7 F7)."""
    t = _t(0.42)
    rng = np.random.default_rng(6)
    swoosh = _bp(rng.standard_normal(len(t)), 2500, 9000) * np.sin(np.pi * np.clip(t / 0.3, 0, 1)) ** 2 * 0.25
    x = swoosh
    for k, p in enumerate((89, 93, 96, 101)):
        s = 0.05 * k
        tt = np.maximum(0, t - s)
        ph = 2 * np.pi * hz(p) * tt
        x = x + (np.sin(ph) + 0.2 * np.sin(2.76 * ph)) * (t >= s) * np.exp(-tt / 0.07) * (0.7 + 0.1 * k)
    return x


STAR_PITCHES = (89, 91, 93, 96, 98)  # star_1..star_5: F6 G6 A6 C7 D7 (pentatonic, rising with the stars given)


def sfx_star(p=STAR_PITCHES[0]):
    """A sparkle tick: a glassy bell ping on the note with two tiny sparkles an octave and a twelfth above."""
    x = _bell(hz(p), 0.4, 0.09) * 0.9
    for s, q in ((0.03, p + 12), (0.06, p + 19)):
        tt = _t(0.4 - s)
        y = np.sin(2 * np.pi * hz(q) * tt) * np.exp(-tt / 0.035) * 0.35
        i = int(s * SR)
        x[i:i + len(y)] += y
    return x


def sfx_trick():
    """A cheerful "hup!": a springy boing (a sine whose pitch leaps up with a fast wobble) under a short voiced
    "hup" (a buzzy pulse rising 300 -> 420 Hz through two vowel formants, an h breath before it, stopped short)."""
    t = _t(0.4)
    f = 220 + 520 * (1 - np.exp(-t / 0.05)) + 60 * np.sin(2 * np.pi * 16 * t) * np.exp(-t / 0.12)
    boing = _tone(f, 0.4) * np.minimum(1, t / 0.003) * np.exp(-t / 0.12)
    rng = np.random.default_rng(7)
    vt = np.maximum(0, t - 0.02)
    fv = 300 + 120 * np.minimum(1, vt / 0.1)
    ph = np.cumsum(fv) / SR % 1
    buzz = (2 * ph - 1) * (t >= 0.02)
    voice = _bp(buzz, 550, 900) + 0.5 * _bp(buzz, 1100, 1500)
    voice *= np.minimum(1, vt / 0.015) * np.clip((0.15 - t) / 0.01, 0, 1)
    breath = _bp(rng.standard_normal(len(t)), 1000, 4000) * np.clip(1 - t / 0.03, 0, 1) * 0.3
    return 0.7 * boing + 1.6 * voice + breath


def oneshots():
    S = {
        "click": (sfx_click, -4.0, "A soft UI tap: a 90 ms sine blip falling 1250 -> 900 Hz with a tiny click on top."),
        "place": (sfx_place, -1.0, "A squishy boop: a round tone springing up 280 -> 660 Hz with a little wobble."),
        "remove": (sfx_remove, -2.0, "The boop backwards: swells in and falls 650 -> 270 Hz."),
        "palette": (sfx_palette, -2.0, "A paint swish (noise sweeping up) ending in a small wet splat."),
        "dice": (sfx_dice, -2.0, "Dice rattling: eleven plastic ticks, closer and softer as they settle (0.45 s)."),
        "undo": (sfx_undo, -3.0, "A soft rewind blip: two triangle blips, each sliding down, the second lower."),
        "locked": (sfx_locked, -3.0, "A gentle \"nope\": two soft rounded notes a minor third down (A4, F#4)."),
        "coin": (sfx_coin, -1.0, "A coin clink: two bright little metal hits, the second higher (A6, C7)."),
        "grab": (sfx_grab, -1.0, "A piece flying into the tray: a soft rising whoosh and a quick F6-A6-C7-F7 sparkle."),
        "star": (sfx_star, -1.0, "A sparkle tick on F6 (the same as star_1); star_1..star_5 rise F6 G6 A6 C7 D7."),
        "trick": (sfx_trick, -1.0, "A cheerful \"hup!\": a springy boing under a short buzzy voiced \"hup\"."),
    }
    for k, p in enumerate(STAR_PITCHES, 1):
        S[f"star_{k}"] = (lambda p=p: sfx_star(p), -1.0, f"The sparkle tick for {k} star{'s' if k > 1 else ''}.")
    return S


# ---- the music: name -> (title, bpm, beats, [(instrument, notes, gain dB)], description)
def music():
    M = {}
    A2 = lambda f: f() + at(f(), 64)  # noqa: E731  (the A section's accompaniment, again after B)
    snap_a = [(b * 4 + k, .1, 60, 96) for b in range(8) for k in (1, 3)]
    M["musicBuild"] = ("Pet Studio", 116, 96, [
        ("sfz:marimba", nv(HOOK_A, 100), 0),
        ("sfz:glockenspiel", at(melody(HOOK_A, 12, 74, every=2), 64), -12),
        ("synth:pluck", at(nv(HOOK_A, 84, 12), 64), -11),
        ("sfz:vibraphone", at(nv(HOOK_B, 92), 32), -2), ("sfz:glockenspiel", at(nv(B_ANSWER, 76), 32), -12),
        ("synth:pluck", at(pluck_arp(CH_B, 60, 64), 32), -15),
        ("sfz:strings_pizz", A2(lambda: chords(CH_A, "offbeat", 0, 60, 70)), -10),
        ("sfz:strings_pizz", at(chords(CH_B, "offbeat", 0, 60, 64), 32), -12),
        ("sfz:basses_pizz", A2(lambda: bass_bounce(CH_A)) + at(bass_bounce(CH_B, 82), 32), -4),
        (snaps, A2(lambda: snap_a), -9),
        ("kit:cozy", studio_drums(8) + at(studio_drums(8, True), 32) + at(studio_drums(8), 64), -9)],
        "The hook on marimba (C A C D C, then climbing), a vibraphone B section with glockenspiel answers and a "
        "plucky-synth sparkle, then the hook again with a pluck and glockenspiel on top; pizzicato off-beats, a "
        "bouncy pizzicato bass, finger snaps, a soft kick and shaker.")
    tag = [(32, 1, 74), (33, 1, 72), (34, 2, 70), (36, 1, 76), (37, 1, 74), (38, 2, 72),
           (40, .5, 72), (40.5, .5, 69), (41, 1, 65), (42, 2, 69), (44, 1, 70), (45, 1, 69), (46, 2, 67)]
    CH_L = CH_A + ["Bb", "C", "Am Dm", "Gm C7"]
    M["musicLobby"] = ("Waiting Room", 108, 48, [
        ("sfz:celesta_real", nv(HOOK_A, 92) + nv(tag, 88), 0),
        ("sfz:vibraphone", melody(HOOK_A, -12, 60, every=2) + nv(tag, 60, -12), -12),
        ("sfz:strings_pizz", chords(CH_L, "offbeat", 0, 60, 62), -11),
        ("sfz:basses_pizz", C.bass(CH_L, "hop", vel=78), -6),
        (snaps, [(b * 4 + 3, .1, 60, 90) for b in range(12)], -12),
        ("kit:cozy", [(b * 4 + k * .5, .1, 82, 92 if k % 2 else 70) for b in range(12) for k in range(8)], -15)],
        "Lighter, a little slower: the hook on celesta with a soft vibraphone below, a four-bar tag, pizzicato "
        "off-beats and a hopping bass, one snap a bar and a quiet shaker; no kick.")
    M["musicRunway"] = ("Catwalk", 122, 64, [
        ("synth:pluck", nv(WALK_A, 100) + at(nv(WALK_B, 92), 32), -2),
        ("sfz:marimba", at(nv(WALK_B, 84, -12), 32), -8),
        ("sfz:trumpet_stac", [(b + bar * 4, .25, p, 96) for bar in (1, 3, 5) for b in (2.5, 3)
                              for p in C.voicing(CH_WA[bar].split()[0], 0, 65)], -9),
        ("sfz:violins_pizz", chords(CH_WA, "offbeat", 0, 62, 74) + at(chords(CH_WB, "offbeat", 0, 62, 70), 32), -10),
        ("sfz:bass_finger", bass_disco(CH_WA) + at(bass_disco(CH_WB), 32), -3),
        ("kit:disco", runway_drums(16), -6), ("kit:cozy", hand_perc(16, "tamb"), -12)],
        "A strut: four-on-the-floor kick, snare and claps on 2 and 4, open hats on the off-beats, a tambourine; an "
        "octave disco bass; a plucky-synth riff with a blue grace note and trumpet stabs, then a longer-note B "
        "section with marimba; pizzicato off-beats. The top octave is left clear for the star sounds.")
    title, *rest = M["musicRunway"]
    M["musicRunway_cute"] = ("Catwalk: cute / silly", *rest)
    M.update(runways())
    return M


# ---- the themed runways: one strut per style family (118-124 BPM, 16 bars, about 30 s), so a round's theme picks its
# walk music. Each has its own melody and band; all leave the top octave (F6 and up) to the star sounds.
GLAM = [(0.5, .25, 76), (1, .5, 72), (1.5, .25, 74), (2, .75, 76), (4.5, .25, 77), (5, .5, 76), (5.5, .5, 72),
        (6, 1, 69), (8.5, .25, 76), (9, .5, 79), (9.5, .25, 77), (10, .75, 76), (12.5, .5, 74), (13, .5, 72),
        (13.5, .5, 71), (14, 1.5, 67)]
WEST = [(0, .5, 67), (.5, .5, 71), (1, 1, 74), (2.5, .5, 71), (3, 1, 74), (4, .5, 76), (4.5, .5, 74), (5, .5, 71),
        (5.5, .5, 69), (6, 2, 67), (8, .5, 72), (8.5, .5, 76), (9, 1, 79), (10.5, .5, 76), (11, 1, 72),
        (12, .5, 74), (12.5, .5, 71), (13, .5, 67), (13.5, .5, 71), (14, 2, 74), (16, .5, 74), (16.5, .5, 78),
        (17, 1, 81), (18.5, .5, 78), (19, 1, 74), (20, .5, 76), (20.5, .5, 72), (21, .5, 76), (21.5, .5, 79),
        (22, 2, 76), (24, .5, 74), (24.5, .5, 71), (25, .5, 67), (25.5, .5, 64), (26, 1, 62), (27, 1, 66),
        (28, 1.5, 66), (29.5, .5, 69), (30, 2, 67)]
SPACE = [(0, 1.5, 71), (1.5, .5, 74), (2, 2, 76), (4, 1.5, 79), (5.5, .5, 76), (6, 2, 74), (8, 1.5, 71),
         (9.5, .5, 74), (10, 1, 76), (11, 1, 79), (12, 4, 78), (16, 1.5, 71), (17.5, .5, 74), (18, 2, 76),
         (20, 1.5, 79), (21.5, .5, 81), (22, 2, 83), (24, 1, 81), (25, 1, 79), (26, 2, 78), (28, 4, 76)]
SPOOK = [(0, .5, 74), (.5, .5, 77), (1, .5, 81), (1.5, .5, 80), (2, 1, 81), (3, .5, 77), (3.5, .5, 74),
         (4, .5, 73), (4.5, .5, 74), (5, .5, 76), (5.5, .5, 77), (6, 1.5, 76), (7.5, .5, 73),
         (8, .5, 74), (8.5, .5, 79), (9, .5, 82), (9.5, .5, 81), (10, 1, 79), (11, 1, 74),
         (12, .5, 73), (12.5, .5, 76), (13, .5, 79), (13.5, .5, 76), (14, 1, 73), (15, 1, 69),
         (16, .5, 74), (16.5, .5, 77), (17, .5, 81), (17.5, .5, 80), (18, 1, 81), (19, .5, 77), (19.5, .5, 74),
         (20, .5, 74), (20.5, .5, 77), (21, .5, 82), (21.5, .5, 81), (22, 1, 77), (23, 1, 74),
         (24, .5, 79), (24.5, .5, 77), (25, .5, 74), (25.5, .5, 70), (26, .5, 73), (26.5, .5, 76), (27, 1, 79),
         (28, 1, 77), (29, 1, 73), (30, 2, 74)]
ROYAL = [(0, .5, 69), (.5, .25, 69), (.75, .25, 71), (1, 1, 74), (2, .5, 78), (2.5, .5, 76), (3, 1, 74),
         (4, .5, 71), (4.5, .5, 74), (5, 1, 79), (6, 1.5, 78), (7.5, .5, 76),
         (8, .5, 73), (8.5, .5, 76), (9, 1, 81), (10, .5, 79), (10.5, .5, 78), (11, 1, 76),
         (12, 1.5, 74), (13.5, .5, 69), (14, 2, 74),
         (16, .5, 71), (16.5, .5, 74), (17, 1, 78), (18, 1, 83), (19, 1, 81),
         (20, .5, 79), (20.5, .5, 78), (21, .5, 76), (21.5, .5, 74), (22, 2, 71),
         (24, .5, 73), (24.5, .5, 74), (25, .5, 76), (25.5, .5, 78), (26, 1, 79), (27, 1, 76),
         (28, 3, 74), (31, .5, 69), (31.5, .5, 73)]
SHANTY = [(0, .5, 69), (.5, .5, 74), (1, .5, 74), (1.5, .5, 76), (2, .5, 77), (2.5, .5, 76), (3, 1, 74),
          (4, .5, 72), (4.5, .5, 76), (5, .5, 76), (5.5, .5, 77), (6, .5, 79), (6.5, .5, 77), (7, 1, 76),
          (8, .5, 74), (8.5, .5, 77), (9, .5, 81), (9.5, .5, 77), (10, .5, 74), (10.5, .5, 72), (11, 1, 69),
          (12, .5, 73), (12.5, .5, 76), (13, .5, 79), (13.5, .5, 76), (14, 1.5, 73), (15.5, .5, 69),
          (16, .5, 69), (16.5, .5, 74), (17, .5, 74), (17.5, .5, 76), (18, .5, 77), (18.5, .5, 76), (19, 1, 74),
          (20, .5, 72), (20.5, .5, 76), (21, .5, 76), (21.5, .5, 77), (22, .5, 79), (22.5, .5, 77), (23, 1, 76),
          (24, .5, 77), (24.5, .5, 74), (25, .5, 70), (25.5, .5, 74), (26, .5, 73), (26.5, .5, 76), (27, 1, 79),
          (28, 1, 77), (29, 1, 76), (30, 2, 74)]
RIFF_ROCK = [(0, .5, 40), (.5, .25, 40), (.75, .25, 40), (1, .5, 43), (1.5, .5, 45), (2.5, .5, 47), (3, .25, 45),
             (3.25, .25, 43), (3.5, .5, 40), (4, .5, 40), (4.5, .25, 40), (4.75, .25, 40), (5, .5, 43), (5.5, .5, 45),
             (6, 1, 50), (7, .5, 47), (7.5, .5, 45)]
ROCK_LEAD = [(0, 1, 76), (1, .5, 74), (1.5, .5, 71), (2, 2, 74), (4, 1, 76), (5, .5, 79), (5.5, .5, 76), (6, 2, 74),
             (8, 1, 74), (9, 1, 76), (10, 2, 79), (12, 4, 81), (16, 1, 76), (17, .5, 74), (17.5, .5, 71), (18, 2, 74),
             (20, 1, 76), (21, .5, 79), (21.5, .5, 81), (22, 2, 83), (24, 1, 81), (25, 1, 79), (26, 2, 76),
             (28, 4, 76)]


def runways():
    R = {}
    sw = lambda notes, a=0.16: [(b + (a if (b * 2) % 2 == 1 else 0), l, p, v) for b, l, p, v in notes]  # noqa: E731
    twice = lambda f: f() + at(f(), 32)  # noqa: E731

    gp = ["Am7", "Fmaj7", "C", "G"] * 4
    glam = nv(GLAM, 100) + at(nv(GLAM, 100), 16)
    R["musicRunway_glam"] = ("Catwalk: glam / fashion", 124, 64, [
        ("synth:pluck", glam, -3), ("sfz:rhodes", at(glam, 32), -6),
        ("synth:super_pad", chords(gp, "held", 0, 57, 54), -15),
        ("synth:pluck", chords(gp, "offbeat", 0, 60, 72), -12),
        ("synth:fm_bass", [(st + k + .5, .35, 33 + (C.ROOT[n] - 9) % 12 + (12 if k % 2 else 0), 100)
                           for st, ln, n in C.chords_at(gp) for k in range(4)], -4),
        ("kit:disco", runway_drums(16), -6), ("kit:cozy", hand_perc(16, "clap"), -10)],
        "Sleek house-pop in A minor (Am7 Fmaj7 C G): a four-on-the-floor kick with open hats and claps, an off-beat "
        "pumping synth bass, soft pad and pluck chord stabs, a short syncopated hook on pluck, then on rhodes.")

    wp = ["G", "G", "C", "G", "D", "C", "G", "D"] * 2
    chicka = [(st + k, .18, p, 84) for st, ln, n in C.chords_at(wp) for k in (1, 3) for p in C.voicing(n, 0, 55)]
    boom = [(st + k, .4, 36 + C.ROOT[n] % 12 + (7 if k == 2 else 0), 100)  # root on 1, the fifth on 3
            for st, ln, n in C.chords_at(wp) for k in (0, 2)]
    hooves = [(b * 4 + k + d, .1, 76 if d == 0 else 77, 96 if d == 0 else 76)  # clip-clop: high, then low a 16th later
              for b in range(16) for k in range(4) for d in (0, .25)]
    R["musicRunway_western"] = ("Catwalk: western / cowboy", 118, 64, [
        ("gm:steel_guitar", nv(WEST, 104), -2), ("sfz:harmonica", at(nv(WEST, 96, -12), 32), -4),
        ("gm:banjo", at([(st + k * .5, .3, C.voicing(n, 0, 67)[k % 3], 80) for st, ln, n in C.chords_at(wp[:8])
                         for k in range(8)], 32), -12),
        ("gtr:sfz:acoustic_guitar", chicka, -8), ("gm:acoustic_bass", boom, -3),
        ("gm:kit:brush", [(b * 4 + k, .2, 38, 90) for b in range(16) for k in (1, 3)]
         + [(b * 4 + k, .2, 36, 84) for b in range(16) for k in (0, 2)], -9),
        ("kit:cozy", hooves, -13)],
        "Twang and boom-chicka in G: a steel-guitar lead, then a harmonica with banjo rolls; the bass on 1 and 3 "
        "(root, fifth), muted guitar chicks and brushes on 2 and 4, woodblock clip-clops like hooves.")

    sp = ["Em", "Cmaj7", "G", "D"] * 4
    R["musicRunway_space"] = ("Catwalk: space / sci-fi", 120, 64, [
        ("synth:virus_lead", at(nv(SPACE, 96), 32), -6), ("synth:pluck", nv(SPACE[:11], 84, -12), -6),
        ("synth:pluck", pluck_arp(sp, 64, 70), -9),
        ("synth:super_pad", chords(sp, "held", 0, 55, 60), -11),
        ("synth:sub_bass", [(st + k * .5, .4, 28 + (C.ROOT[n] - 4) % 12, 96) for st, ln, n in C.chords_at(sp)
                            for k in range(8)], -5),
        ("kit:disco", [(b * 4 + k, .2, 36, 100) for b in range(16) for k in range(4)]
         + [(b * 4 + k * .25, .1, 42, (60, 36, 48, 36)[k % 4]) for b in range(16) for k in range(16)], -8),
        ("kit:cozy", hand_perc(16, "clap"), -11)],
        "Synth-pop out in space, E minor (Em Cmaj7 G D): a sixteenth pluck arpeggio over a wide pad and a pulsing "
        "sub bass, a four-on-the-floor kick with soft ticking hats and claps; a low pluck motif, then a lead synth.")

    kp = ["Dm", "Dm", "Gm", "A7", "Dm", "Bb", "Gm A7", "Dm"] * 2
    ost = [(st + k * .5, .3, C.voicing(n, 0, 62)[(0, 1, 2, 1)[k % 4]] + (12 if k % 8 == 4 else 0), 84 if k % 2 else 96)
           for st, ln, n in C.chords_at(kp) for k in range(int(ln * 2))]
    R["musicRunway_spooky"] = ("Catwalk: spooky", 118, 64, [
        ("gm:harpsichord", nv(SPOOK, 100), -3), ("gm:church_organ", at(nv(SPOOK, 80, -12), 32), -9),
        ("gm:harpsichord", ost, -11), ("gm:drawbar_organ", chords(kp[:8], "held", 0, 50, 56), -16),
        ("sfz:celli_pizz", [(st + k, .4, 38 + (C.ROOT[n] - 2) % 12 + (7 if k == 2 else 0), 100)
                            for st, ln, n in C.chords_at(kp) for k in (0, 2)]
         + [(b * 4 + 3.5, .3, 37 + (b % 2), 84) for b in range(16)], -5),
        ("kit:cozy", [(b * 4 + k, .2, 36, 80) for b in range(16) for k in (0, 2)]
         + [(b * 4 + k, .2, 39, 74) for b in range(16) for k in (1, 3)]
         + [(b * 4 + k, .1, (75, 76)[j % 2], 92) for b in range(16) for j, k in enumerate((.5, 1.75, 2.5, 3.75))], -9)],
        "Playful-creepy in D minor: a harpsichord tune with a sneaky chromatic turn, a bouncing harpsichord "
        "ostinato and a soft drawbar organ, then the tune on a church organ an octave down; pizzicato cellos tiptoe "
        "with a chromatic pickup, rattling woodblock bones, soft kick and claps.")

    rp = ["D", "G", "A", "D", "Bm", "G", "A", "D"] * 2
    R["musicRunway_royal"] = ("Catwalk: royal / majestic", 120, 64, [
        ("sfz:trumpet", nv(ROYAL, 106), -2), ("sfz:horn", at(nv(ROYAL, 96, -12), 32), -3),
        ("sfz:trumpet_stac", at([(st + k, .2, p, 100) for st, ln, n in C.chords_at(rp[:8]) for k in (0, 1.5)
                                 for p in C.voicing(n, 0, 69)], 32), -9),
        ("gm:brass_section", [(st, .3, p, 96) for st, ln, n in C.chords_at(rp) for p in C.voicing(n, 0, 57)], -11),
        ("sfz:violins_spic", chords(rp, "arp", 0, 62, 74), -10),
        ("sfz:cellos_spic", [(st + k * .5, .3, 38 + (C.ROOT[n] - 2) % 12, 92 if k % 2 == 0 else 76)
                             for st, ln, n in C.chords_at(rp) for k in range(8)], -6),
        ("gm:timpani", [(b * 4, .5, 38 + (C.ROOT[rp[b]] - 2) % 12, 110) for b in range(16)], -8),
        ("kit:band", [(b * 4 + k, .2, 36, 100) for b in range(16) for k in (0, 2)]
         + [(b * 4 + k, .2, 38, 100) for b in range(16) for k in (1, 3)]
         + [(b * 4 + 3.5 + k * .125, .1, 38, 60 + 10 * k) for b in range(16) if b % 2 for k in range(4)]
         + [(b * 4, .8, 49, 90) for b in range(0, 16, 4)], -7)],
        "A brass-and-strings fanfare strut in D: a trumpet tune (then French horns), brass and trumpet stabs, "
        "spiccato violins and cellos marching in eighths, timpani on every bar, snare on 2 and 4 with ruffs.")

    pp = ["Dm", "C", "Dm", "A7", "Dm", "C", "Bb A7", "Dm"] * 2
    R["musicRunway_pirate"] = ("Catwalk: pirate / ocean", 120, 64, [
        ("sfz:accordion", sw(nv(SHANTY, 100)), -2), ("gm:fiddle", sw(at(nv(SHANTY, 96), 32)), -5),
        ("sfz:accordion", sw([(st + k, .35, p, 76) for st, ln, n in C.chords_at(pp) for k in (1, 3)
                              for p in C.voicing(n, 0, 57)]), -10),
        ("sfz:basses_pizz", [(st + k, .4, 38 + (C.ROOT[n] - 2) % 12 + (7 if k == 2 else 0), 100)
                             for st, ln, n in C.chords_at(pp) for k in (0, 2)], -4),
        ("kit:cozy", [(b * 4 + k, .2, 36, 104) for b in range(16) for k in (0, 2)]
         + [(b * 4 + k, .2, 39, 100) for b in range(16) for k in (1, 3)]
         + sw([(b * 4 + k * .5, .1, 54, 74 if k % 2 else 60) for b in range(16) for k in range(8)]), -8)],
        "A swung sea-shanty strut in D minor: an accordion tune (then a fiddle), oom-pah accordion chords and a "
        "pizzicato bass, stomps on 1 and 3, claps on 2 and 4, a swung tambourine.")

    kr = ["E5", "E5", "G5", "A5", "E5", "E5", "C5", "D5"] * 2
    riff = [(b, l, p, 110) for b, l, p in RIFF_ROCK]
    riff += [(b, l, p + 7, 100) for b, l, p in RIFF_ROCK]  # the fifth on top: power-chord riffing
    hits = lambda o, root: [(o, 1.5, root, 112), (o, 1.5, root + 7, 104), (o + 1.5, .5, root, 112),  # noqa: E731
                            (o + 1.5, .5, root + 7, 104), (o + 2, 2, root, 116), (o + 2, 2, root + 7, 108)]
    gtr8 = riff + at(riff, 16) + hits(8, 43) + hits(12, 45) + hits(24, 48) + hits(28, 50)
    R["musicRunway_rock"] = ("Catwalk: rock star", 122, 64, [
        ("sfz:egtr_drive", gtr8 + at(gtr8, 32), -3), ("gm:overdrive_guitar", at(nv(ROCK_LEAD, 100), 32), -7),
        ("sfz:bass_finger", [(st + k * .5, .4, 28 + (C.ROOT[n] - 4) % 12, 104 if k % 2 == 0 else 90)
                             for st, ln, n in C.chords_at(kr) for k in range(8)], -4),
        ("kit:band", [(b * 4 + k, .2, 36, 110) for b in range(16) for k in (0, 1.5, 2)]
         + [(b * 4 + k, .2, 38, 112) for b in range(16) for k in (1, 3)]
         + [(b * 4 + k * .5, .1, 42, 90 if k % 2 == 0 else 70) for b in range(16) for k in range(8)]
         + [(b * 4, .8, 49, 100) for b in range(0, 16, 4)]
         + [(b * 4 + 3 + k * .25, .2, (50, 48, 47, 45)[k], 100) for b in (7, 15) for k in range(4)], -6)],
        "A rock strut in E: a chunky distorted power-chord riff (E G A, power-chord hits on G, A, C and D), then a "
        "singing overdriven lead on top; a driving bass in eighths, a rock kit with crashes and tom fills.")
    return R


# ---- the stings (seconds, 60 BPM): name -> (seconds, parts, loudness LUFS, description). They sit 1-3 LU over the
# music (it ducks under them); the peaks stay at or under -1 dBFS.
def chord(t, l, ps, v):
    return [(t, l, p, v) for p in ps]


def roll(start, end, vel0=30, vel1=100, step=.04, note=38):
    k = int((end - start) / step)
    return [(start + j * step, .05, note, int(vel0 + (vel1 - vel0) * (j / max(1, k - 1)) ** 2)) for j in range(k)]


def stings():
    S = {}
    F = (53, 57, 60, 65)  # F major, brass voicing
    S["reveal"] = (1.3, [
        ("kit:cozy", roll(0, .48, 40, 105, .06) + [(.55, .2, 36, 124), (.55, .6, 49, 120), (.55, .2, 39, 110)], -2),
        ("sfz:trumpet_stac", [(.45, .1, 72, 104)], -4),
        ("sfz:trumpet", [(.55, .7, 77, 112)], -4),
        ("gm:brass_section", chord(.55, .7, F, 112), -3),
        ("sfz:marimba", [(.45, .1, 72, 104)] + chord(.55, .4, (65, 69, 72, 77), 110), -6),
        ("sfz:glockenspiel", chord(.55, .6, (89, 93, 96), 104), -9),
        ("sfz:basses_pizz", [(.55, .4, 41, 120)], -6)], -12.0,
        "A quick snare pickup, then ta-DA: a trumpet C to F over a brass F major chord, marimba and glockenspiel, "
        "a kick, a crash and a clap.")
    S["reveal_long"] = (2.6, [
        ("kit:cozy", roll(0, 1.5, 25, 110) + [(1.6, .2, 36, 124), (1.6, 1, 49, 124), (1.6, .2, 39, 110)], -2),
        ("gm:timpani", roll(0, 1.5, 20, 90, .07, 41) + [(1.6, 1, 41, 124)], -6),
        ("sfz:trumpet_stac", [(1.35, .1, 72, 100), (1.45, .1, 69, 100), (1.5, .1, 72, 104)], -4),
        ("sfz:trumpet", [(1.6, 1, 77, 114)], -4), ("gm:brass_section", chord(1.6, 1, F, 114), -3),
        ("sfz:marimba", chord(1.6, .5, (65, 69, 72, 77), 110), -6),
        ("sfz:glockenspiel", chord(1.6, .9, (89, 93, 96), 104), -9),
        (sparkle, [(1.65 + k * .04, .1, (89, 93, 96, 101, 105)[k % 5], 80) for k in range(12)], -12),
        ("sfz:basses_pizz", [(1.6, .5, 41, 120)], -6)], -12.0,
        "A 1.5 s drumroll (snare and timpani, building), ta-ta-ta (C A C, the hook's head) into a big brass F "
        "major ta-DA with a crash and a sparkle run.")
    S["walkStart"] = (1.5, [
        ("sfz:vibraphone", [(0, .3, 84, 110), (.2, .6, 89, 116)], -2),
        ("sfz:glockenspiel", [(0, .3, 96, 100), (.2, .6, 101, 106)], -8),
        ("sfz:trumpet_stac", chord(.55, .12, (69, 72, 77), 110) + chord(.75, .3, (69, 72, 77), 118), -5),
        ("kit:disco", [(.55, .2, 36, 120), (.75, .2, 36, 124), (.75, .2, 38, 110), (.75, .4, 46, 100)], -4),
        ("kit:cozy", [(.75, .2, 39, 110), (.75, .6, 49, 96)], -8),
        ("sfz:bass_finger", [(.55, .15, 41, 110), (.75, .3, 53, 118)], -6)], -12.0,
        "Ding-ding (a spotlight: vibraphone and glockenspiel, C to F), then ba-BAM: two trumpet stabs with the "
        "disco kick, snare, open hat and a crash.")
    S["podium"] = (2.3, [
        ("sfz:trumpet", [(0, .12, 72, 104), (.15, .12, 72, 104), (.3, .12, 72, 108), (.45, .9, 77, 116)], -3),
        ("gm:brass_section", [(0, .12, 60, 96), (.15, .12, 60, 96), (.3, .12, 60, 100)] + chord(.45, 1.1, F, 114), -4),
        ("sfz:marimba", chord(.45, .6, (65, 69, 72, 77), 110), -7),
        ("sfz:glockenspiel", [(.45 + k * .07, .3, p, 96) for k, p in enumerate((89, 93, 96, 101))], -9),
        ("gm:choir", chord(.45, 1.5, (65, 69, 72), 96), -10),
        ("kit:cozy", [(.45, .2, 36, 124), (.45, 1.2, 49, 124), (.45, .3, 83, 110)], -4),
        (applause, [(.4, 1.9, 60, 110)], -6),
        ("sfz:basses_pizz", [(.45, .6, 41, 124)], -6)], -11.0,
        "A trumpet ta-ta-ta-DAA (C C C F) over a brass F major chord, marimba, a glockenspiel run and a choir "
        "\"aah\", a crash and sleigh bells, and a crowd clapping and cheering under it.")
    S["podium_long"] = (5.0, [
        ("sfz:trumpet", [(0, .12, 72, 104), (.15, .12, 72, 104), (.3, .12, 72, 108), (.45, .8, 77, 116),
                         (1.3, .15, 76, 104), (1.5, .15, 74, 104), (1.7, .15, 76, 106), (1.9, 2.2, 81, 118)], -3),
        ("gm:brass_section", [(0, .12, 60, 96), (.15, .12, 60, 96), (.3, .12, 60, 100)] + chord(.45, .8, F, 112)
         + chord(1.3, .55, (58, 62, 65, 70), 108) + chord(1.9, 2.2, F + (69,), 118), -4),
        ("sfz:marimba", chord(.45, .5, (65, 69, 72, 77), 110) + chord(1.9, .6, (65, 69, 72, 77), 116), -7),
        ("sfz:glockenspiel", [(1.9 + k * .06, .3, p, 96) for k, p in enumerate((89, 93, 96, 101, 105, 108))], -9),
        ("gm:choir", chord(1.9, 2.6, (65, 69, 72, 77), 104), -9),
        ("gm:timpani", roll(1.3, 1.85, 40, 100, .05, 41) + [(1.9, 1.5, 41, 124)], -6),
        ("kit:cozy", [(.45, .2, 36, 120), (.45, .6, 49, 110), (1.9, .2, 36, 124), (1.9, 2, 49, 124),
                      (1.9, 1, 83, 110)], -4),
        (applause, [(.4, 4.5, 60, 116)], -5),
        ("sfz:basses_pizz", [(.45, .5, 41, 120), (1.3, .5, 46, 116), (1.9, 1, 41, 124)], -6)], -11.0,
        "The podium fanfare made longer: ta-ta-ta-DAA, a Bb answer (E D E), a timpani roll into a held F major "
        "brass and choir chord with a glockenspiel run, and the crowd cheering to the end.")
    gliss = [(k * .03, .12, p, 70 + 2 * k) for k, p in enumerate((77, 79, 81, 82, 84, 86, 88, 89, 91, 93, 94, 96,
                                                                     98, 100, 101))]
    S["rankUp"] = (1.9, [
        ("sfz:glockenspiel", gliss, -6), (sparkle, [(.1 + k * .035, .1, 96 + (k * 5) % 14, 70) for k in range(12)], -12),
        ("sfz:trumpet", [(.5, .12, 72, 108), (.65, .12, 77, 110), (.8, 1, 81, 118)], -3),
        ("gm:brass_section", chord(.8, 1, F + (69,), 114), -4),
        ("sfz:marimba", [(.5, .1, 72, 100), (.65, .1, 77, 100)] + chord(.8, .5, (69, 72, 77, 81), 110), -7),
        ("gm:tinker_bell", [(.8, .9, 101, 96)], -12),
        ("kit:cozy", [(.8, .2, 36, 120), (.8, .9, 49, 116), (.8, .4, 81, 110)], -6),
        ("sfz:basses_pizz", [(.8, .5, 41, 120)], -7)], -11.0,
        "A magical glockenspiel shimmer climbing two octaves with sparkles, then a trumpet fanfare C F A over a "
        "brass F major chord, marimba, a bell, a triangle and a crash.")
    S["rankUp_long"] = (3.5, [
        ("sfz:glockenspiel", gliss + [(1.6 + k * .03, .12, p + 5, 74 + k) for k, p in enumerate(
            (77, 79, 81, 82, 84, 86, 88, 89, 91, 93))], -6),
        ("sfz:harp", [(k * .035, .3, p, 80) for k, p in enumerate((53, 57, 60, 65, 69, 72, 77, 81, 84, 89))], -8),
        (sparkle, [(.1 + k * .04, .1, 96 + (k * 5) % 14, 70) for k in range(30)], -12),
        ("sfz:trumpet", [(.5, .12, 72, 108), (.65, .12, 77, 110), (.8, .7, 81, 116),
                         (1.6, .12, 79, 108), (1.75, .12, 81, 110), (1.9, 1.5, 84, 120)], -3),
        ("gm:brass_section", chord(.8, .7, F + (69,), 112) + chord(1.6, .3, (58, 62, 65, 70), 108)
         + chord(1.9, 1.5, (60, 65, 69, 72, 77), 118), -4),
        ("sfz:marimba", chord(.8, .5, (69, 72, 77, 81), 110) + chord(1.9, .5, (72, 77, 81, 84), 116), -7),
        ("gm:tinker_bell", [(.8, .9, 101, 96), (1.9, 1.4, 108, 100)], -12),
        ("kit:cozy", [(.8, .2, 36, 116), (.8, .5, 81, 110), (1.9, .2, 36, 124), (1.9, 1.5, 49, 124),
                      (1.9, 1, 83, 104)], -6),
        ("sfz:basses_pizz", [(.8, .5, 41, 116), (1.6, .3, 46, 112), (1.9, 1, 41, 124)], -7)], -11.0,
        "The rank-up made longer: a harp and glockenspiel shimmer, the C F A fanfare, a second shimmer and a higher "
        "answer (G A C) landing on a held F major chord with bells and a crash.")
    S["goal"] = (1.0, [
        ("kit:cozy", [(0, .1, 69, 110), (.16, .1, 54, 100), (.16, .2, 39, 96)], -6),
        ("sfz:marimba", [(0, .08, 72, 104), (.08, .08, 77, 108)] + chord(.16, .5, (69, 72, 77), 110), -3),
        ("sfz:glockenspiel", chord(.16, .6, (89, 93, 96), 108), -6),
        (sparkle, [(.2 + k * .04, .1, (96, 101, 105)[k % 3], 70) for k in range(6)], -12)], -13.0,
        "Cha-ching: a shaker \"cha\" and a marimba C-F pickup into a marimba + glockenspiel F major chord with a "
        "tambourine, a clap and sparkles.")
    S["goal_long"] = (1.8, [
        ("kit:cozy", [(0, .1, 69, 110), (.16, .1, 54, 100), (.16, .2, 39, 96), (.7, .5, 81, 100)], -6),
        ("sfz:marimba", [(0, .08, 72, 104), (.08, .08, 77, 108)] + chord(.16, .4, (69, 72, 77), 110)
         + [(.5, .1, 74, 100), (.6, .1, 76, 104)] + chord(.7, .9, (72, 77, 81), 112), -3),
        ("sfz:glockenspiel", chord(.16, .4, (89, 93, 96), 104) + chord(.7, .9, (93, 96, 101), 110), -6),
        ("sfz:strings_pizz", chord(.7, .3, (53, 60, 65), 110), -9),
        (sparkle, [(.75 + k * .04, .1, (96, 101, 105)[k % 3], 70) for k in range(10)], -12)], -13.0,
        "The goal chime with an answer: cha-ching, then D-E up to a higher F major chord with pizzicato, a "
        "triangle and sparkles.")
    S["drumroll"] = (2.6, [
        (snare_roll, [(0, 1.95, 60, 120)], -7),
        ("gm:timpani", roll(0, 1.95, 12, 70, .06, 41), -14),
        ("kit:cozy", [(1.95, .2, 36, 124), (1.95, .3, 38, 124), (1.95, 1.2, 49, 124), (1.95, .3, 83, 104)], 0),
        ("sfz:basses_pizz", [(1.95, .5, 41, 120)], -9)], -13.0,
        "A real snare roll: even double strokes speeding up from 24 to 30 a second with the wires buzzing, a "
        "crescendo from soft to full over 1.95 s (a soft timpani roll under it), ending on a kick + snare + crash "
        "and sleigh-bell hit, the podium's own cymbal.")
    S["fade"] = (0.6, [
        (whoosh, [(0, .6, 60, 110)], 0),
        (sparkle, [(.18 + k * .05, .1, (93, 96, 101, 98, 96)[k], 50) for k in range(5)], -16)], -17.0,
        "A soft whoosh (noise sweeping up and back down) with a faint sparkle at its height.")
    return S


# ---- finishing and checks
def loudness(y):
    import pyloudnorm as pyln

    return pyln.Meter(SR).integrated_loudness(y.T.astype(np.float64))


def finish_shot(y, seconds, peak_db, mono=True, fade=0.3):
    """A one-shot: mono, started on its first sample (leading silence cut), cut to the length with a fade over the
    last `fade` of it (a 1 ms fade-in so the first sample doesn't click), normalized to its peak."""
    if y.ndim == 2 and mono:
        y = y.mean(axis=0, keepdims=True)
    y = np.atleast_2d(y).astype(np.float64)
    env = np.abs(y).max(axis=0)
    first = int(np.argmax(env > env.max() * 10 ** (-50 / 20)))
    y = y[:, first:]
    n = int(seconds * SR)
    y = np.pad(y, ((0, 0), (0, max(0, n - y.shape[1]))))[:, :n].copy()
    f = int(n * fade)
    y[:, -f:] *= np.linspace(1, 0, f) ** 2
    y[:, :int(0.001 * SR)] *= np.linspace(0, 1, int(0.001 * SR))
    return (y / (np.abs(y).max() + 1e-12) * 10 ** (peak_db / 20)).astype(np.float32)


STING_FADE = {"drumroll": 0.17}  # the share of the end faded out; the drumroll's hit (at 1.95 s) stays clear of it


def level_shot(y, target, limit=False):
    """Bring a sting to its loudness target with the peak at or under -1 dBFS: without `limit` it stops at -1 dBFS
    (and may fall short of the target); with it, a fast limiter takes the peaks down so the target is met."""
    if not limit:
        g = min(target - loudness(y), -1.0 - 20 * np.log10(np.abs(y).max() + 1e-12))
        return (y * 10 ** (g / 20)).astype(np.float32)
    from pedalboard import Limiter

    raw, g = y.astype(np.float32), 10 ** ((target - loudness(y)) / 20)
    for _ in range(5):
        y = Limiter(threshold_db=-1.5, release_ms=40)(raw * np.float32(g), SR) * np.float32(10 ** (-1 / 20))
        y = np.clip(y, -10 ** (-1 / 20), 10 ** (-1 / 20))
        g *= 10 ** ((target - loudness(y)) / 20)
    return y.astype(np.float32)


def render_loop(parts, bpm, beats):
    """A seamless loop levelled to LUFS: rendered once at a guess, measured, rendered again at the corrected level
    (the render is deterministic, so the second pass is the first one moved by the correction, limiter included)."""
    level = -17.0
    for _ in range(3):
        y = C.render(parts, bpm, beats, True, level)
        err = LUFS - loudness(y)
        if abs(err) < 0.15:
            break
        level += err
    return y


def save(y, name):
    """Write a file the way every player and the game import expect it: stereo (a mono one-shot goes in both
    channels), 44.1 kHz, as `<name>.ogg` plus a 16-bit `preview/<name>.wav` copy. Each is written to a temp file and
    then renamed over the old one, so a player or OneDrive never catches a half-written file."""
    y = np.asarray(y, np.float32)
    if y.shape[0] == 1:
        y = np.vstack([y, y])
    (OUT / "preview").mkdir(exist_ok=True)
    for final in (OUT / f"{name}.ogg", OUT / "preview" / f"{name}.wav"):
        tmp = final.with_name(f".{final.stem}.tmp{final.suffix}")
        write_audio(y, tmp)
        os.replace(tmp, final)
    return y


PLAY_ALL = """<script>
let stop = false;
async function playAll(id) {
  stop = false;
  document.querySelectorAll('button.play').forEach(b => b.disabled = true);
  for (const a of document.querySelectorAll('#' + id + ' audio')) {
    if (stop) break;
    const row = a.closest('tr');
    row.classList.add('now');
    a.currentTime = 0;
    try {
      await a.play();
      await new Promise(r => { a.onended = r; a.onerror = r; a.onpause = r; });
    } catch (e) { row.querySelector('.err').textContent = 'could not play: ' + e.name; }
    row.classList.remove('now');
    await new Promise(r => setTimeout(r, 500));
  }
  document.querySelectorAll('button.play').forEach(b => b.disabled = false);
}
document.addEventListener('error', e => {
  if (e.target.tagName === 'AUDIO') e.target.closest('tr').querySelector('.err').textContent = 'this file did not load';
}, true);
</script>"""


def ogg_jump(path):
    """The loop-point jump measured on the decoded .ogg (Vorbis can smear a file's first and last few ms)."""
    import soundfile as sf

    y, _ = sf.read(str(path), always_2d=True)
    return C.check(y.T, True)[2]


def page(info):
    groups = (("music", "Music loops (play looped)"), ("sting", "Stings (play once)"), ("sfx", "One-shots"))
    body = ""
    for kind, title in groups:
        button = (f' <button class="play" onclick="playAll(\'{kind}\')">Play all in order</button> '
                  '<button onclick="stop = true; document.querySelectorAll(\'audio\').forEach(a => a.pause())">Stop'
                  '</button>' if kind != "music" else "")
        rows = "".join(
            f'<tr><td><b>{html.escape(i["name"])}</b>{" &middot; " + html.escape(i["title"]) if i.get("title") else ""}'
            f'<br><span class="m">{html.escape(i["desc"])}</span></td><td>{i["seconds"]} s'
            f'{"<br>" + str(i["bpm"]) + " BPM" if i.get("bpm") else ""}<br><span class="m">'
            f'{str(i["lufs"]) + " LUFS, " if i.get("lufs") is not None else ""}peak {i["peak_db"]} dBFS</span></td>'
            f'<td><audio controls{" loop" if i.get("loop") else ""} preload="metadata" src="{html.escape(i["name"])}.ogg">'
            f'</audio><br><a class="m" href="preview/{html.escape(i["name"])}.wav">WAV</a> <span class="err"></span>'
            f'</td></tr>' for i in info if i["kind"] == kind)
        body += f'<h2>{title}{button}</h2><table id="{kind}">{rows}</table>\n'
    return ('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Build a Pet sounds</title>\n<style>:root{--bg:#f7f3ec;--fg:#1d1c1a;--line:#ddd6ca;--m:#7d776d}'
            '@media (prefers-color-scheme:dark){:root{--bg:#161513;--fg:#ece8df;--line:#38352f;--m:#9a9488}}'
            'body{font:15px/1.5 system-ui;background:var(--bg);color:var(--fg);max-width:980px;margin:24px auto;'
            'padding:0 16px}table{border-collapse:collapse;width:100%}td{border:1px solid var(--line);padding:8px;'
            'vertical-align:top}.m{color:var(--m);font-size:.9em}audio{width:260px;max-width:100%}'
            'tr.now td{background:var(--line)}.err{color:#c0392b}h2 button{font:inherit;font-size:.6em;margin-left:8px}'
            '</style>\n'
            '<h1>Build a Pet sounds</h1><p class="m">File names are the game\'s Sounds.luau slots. Music is levelled to '
            '-14 LUFS, stings to -11..-17 LUFS (peaks under -1 dBFS); one-shots are dry and start on '
            'their first sample. Every file is stereo 44.1 kHz .ogg, with a 16-bit WAV copy in preview/ (the WAV link '
            'under each player). The _long stings are the music brief\'s longer versions; the plain ones fit the SFX '
            'list. Some one-shots are very short and soft (click is 0.09 s): "Play all in order" plays them one after '
            'another with a 0.5 s gap.</p>\n' + body + PLAY_ALL)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    want = lambda name: ONLY is None or name in ONLY  # noqa: E731
    info = []
    for name, (title, bpm, beats, parts, desc) in music().items():
        if not want(name):
            continue
        y = render_loop(parts, bpm, beats)
        save(y, name)
        C.midi(parts, bpm, 4, OUT / f"{name}.mid")
        rms, pk, jump = C.check(y, True)
        info.append({"name": name, "title": title, "kind": "music", "bpm": bpm, "seconds": round(y.shape[1] / SR, 2),
                     "loop": True, "loop_jump": jump, "loop_jump_ogg": ogg_jump(OUT / f"{name}.ogg"),
                     "lufs": round(loudness(y), 1), "peak_db": pk, "desc": desc})
        print(info[-1], flush=True)
    for name, (secs, parts, target, desc) in stings().items():
        if not want(name):
            continue
        y = finish_shot(C.render(parts, 60, secs, False, -16), secs, -1.0, mono=False, fade=STING_FADE.get(name, 0.3))
        y = save(level_shot(y, target), name)
        _, pk, _ = C.check(y, False)
        info.append({"name": name, "kind": "sting", "seconds": round(y.shape[1] / SR, 2), "loop": False,
                     "lufs": round(loudness(y), 1), "peak_db": pk, "desc": desc})
        print(info[-1], flush=True)
    for name, (fn, peak, desc) in oneshots().items():
        if not want(name):
            continue
        x = fn()
        y = save(finish_shot(x, len(x) / SR, peak), name)
        _, pk, _ = C.check(y, False)
        lu = loudness(np.pad(y, ((0, 0), (0, max(0, int(.45 * SR) - y.shape[1]))))) if y.shape[1] > 0 else None
        info.append({"name": name, "kind": "sfx", "seconds": round(y.shape[1] / SR, 2), "loop": False,
                     "lufs": round(lu, 1), "peak_db": pk, "desc": desc})
        print(info[-1], flush=True)
    if ONLY is not None and (OUT / "info.json").exists():  # a partial render: swap its rows into the old list, in order
        new = {i["name"]: i for i in info}
        old = json.loads((OUT / "info.json").read_text())
        kept = [new.pop(i["name"], i) for i in old]
        order = [n for n in [*music(), *stings(), *oneshots()]]
        info = sorted(kept + list(new.values()), key=lambda i: order.index(i["name"]) if i["name"] in order else 999)
    (OUT / "info.json").write_text(json.dumps(info, indent=1))
    (OUT / "index.html").write_text(page(info), encoding="utf-8")
