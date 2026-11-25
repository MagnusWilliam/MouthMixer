"""Boss Your Friends v3 (requests/BossYourFriends.md, "v3 update"): the first boss's own fight song, "Scrapjaw
Rampage", and the "Scrapjaw Wake" sting. Harder than Boss Rush (tools/boss_your_friends_music.py) from bar 1:
168 BPM instead of 144, D minor with a phrygian Eb grind, a distorted guitar + fuzz bass riff already in phase 1,
busier kick, hydraulic jaw hisses and grinder rattles on the riff's chromatic notes.
- musicFight_v3 / musicFight2_v3 / musicFight3_v3 "Scrapjaw Rampage 1-3": stems of ONE 48-bar song (68.571 s, same
  loop point): A hook, A hook, B (Gm/Eb, the second intensity: 16th hats, lead on long notes), C half-time grind
  breakdown (Dm/Eb), A hook, D build (climbing arpeggios, snare build, riser into the loop).
  P1 drums, fuzz bass, distorted riff guitar, chip lead + saw double, anvils, clanks, jaw hisses.
  P2 + double-kick bursts and ride, a second (amped) rhythm guitar, brass stabs, 16th pluck arps, an overdriven
  guitar doubling the lead. P3 + continuous double kick, d-beat snare, crashes every bar, choir, synth brass, a chip
  harmony, timpani, orchestra hits, eye-laser zaps and risers.
- stingAwakened_v3 "Scrapjaw Wake" (4.0 s): servo + jaw hisses and the riff speeding up into the roar hit at 3.35 s.
Renders into listening/boss-your-friends/ (.ogg, .mid; entries added to info.json and index.html).
Usage: python tools/scrapjaw_music.py [--only=name,...] [--solo=musicFight3_v3]  (--solo prints each part's LUFS)
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

sys.path.insert(0, str(Path(__file__).resolve().parent))
import boss_your_friends_music as BY  # noqa: E402  (its scrap sounds; also registers the chord names)
import cozy_music as C  # noqa: E402
from boss_your_friends_music import _bp, _place, anvil, at, boom, clank, nv, riser, servo  # noqa: E402
from build_a_pet_audio import finish_shot, level_shot, loudness, ogg_jump, render_loop  # noqa: E402
from goo_lab_music import hz  # noqa: E402

from mouthmixer.arrange.render import write_audio  # noqa: E402

SR = C.SR
OUT = BY.OUT
ARGS = {a.split("=")[0]: a.split("=", 1)[1] for a in sys.argv[1:] if "=" in a}
ONLY = ARGS["--only"].split(",") if "--only" in ARGS else None
BPM = 168
C.TONES.update({"Dm": [2, 5, 9], "Gm": [7, 10, 2], "Eb": [3, 7, 10]})
C.ROOT.update({"Dm": 2, "Gm": 7, "Eb": 3})

# ---- the song: A A B C A D, 8 bars each
CH_A = ["Dm", "Dm", "Bb", "C", "Dm", "Dm", "Bb", "A"]
CH_B = ["Gm", "Gm", "Eb", "Eb", "Gm", "Gm", "A", "A"]
CH_C = ["Dm", "Eb", "Dm", "Eb", "Dm", "Eb", "Bb", "A"]
CH_D = ["Bb", "Bb", "C", "C", "Dm", "Eb", "A", "A"]
SONG = CH_A + CH_A + CH_B + CH_C + CH_A + CH_D
BARS = len(SONG)
SEC = {"A": (0, 8, 32), "B": (16,), "C": (24,), "D": (40,)}
STARTS = (0, 8, 16, 24, 32, 40)


def section(bar):
    return next(k for k, v in (("D", 40), ("A", 32), ("C", 24), ("B", 16), ("A", 0)) if bar >= v)


# the Scrapjaw hook (2 bars, D minor): a grinding chromatic stutter on D (D D Eb D), a jump up the chord to C,
# then a falling answer; the answers turn it over Bb-C and Bb-A
HOOK = [(0, .25, 74), (.25, .25, 74), (.5, .25, 75), (.75, .25, 74), (1, .5, 77), (1.5, .5, 74), (2, .5, 81),
        (2.5, .25, 80), (2.75, .25, 81), (3, 1, 84),
        (4, .5, 82), (4.5, .5, 81), (5, .5, 79), (5.5, .25, 77), (5.75, .25, 79), (6, .5, 81), (6.5, .5, 77), (7, 1, 74)]
ANS1 = [(0, .75, 82), (.75, .25, 81), (1, .5, 77), (1.5, .5, 74), (2, .5, 77), (2.5, .5, 82), (3, 1, 81),
        (4, .75, 79), (4.75, .25, 76), (5, .5, 72), (5.5, .5, 76), (6, .5, 79), (6.5, .5, 81), (7, 1, 84)]
ANS2 = [(0, .75, 82), (.75, .25, 81), (1, .5, 77), (1.5, .5, 74), (2, .5, 77), (2.5, .5, 82), (3, 1, 86),
        (4, 1.5, 85), (5.5, .5, 81), (6, .5, 79), (6.5, .5, 76), (7, .5, 73), (7.5, .5, 76)]
A_LEAD = HOOK + at(ANS1, 8) + at(HOOK, 16) + at(ANS2, 24)
B_LEAD = [(0, 1.5, 79), (1.5, .5, 82), (2, 1, 86), (3, 1, 84), (4, 2, 82), (6, 1, 81), (7, 1, 79),
          (8, 1.5, 82), (9.5, .5, 79), (10, 2, 75), (12, 1, 79), (13, 1, 82), (14, 2, 87),
          (16, 1.5, 79), (17.5, .5, 81), (18, 1, 82), (19, 1, 86), (20, 2, 84), (22, 1, 82), (23, 1, 81),
          (24, 3, 81), (27, .5, 85), (27.5, .5, 88), (28, 3.5, 88)]


def d_lead():
    """The build: the chord climbed in eighths, an octave higher every two bars, a sixteenth run up the A chord."""
    out = []
    for i, n in enumerate(CH_D):
        ps = C.voicing(n, 0, 62 + 5 * (i // 2))
        seq = ps + [ps[0] + 12, ps[1] + 12, ps[0] + 12, ps[2], ps[1]]
        if i < 7:
            out += [(i * 4 + k * .5, .45, seq[k % 8]) for k in range(8)]
        else:
            run = [69, 73, 76, 77, 79, 81, 82, 85, 88, 89, 91, 93]
            out += [(i * 4 + k * .25, .22, run[k]) for k in range(12)] + [(i * 4 + 3, 1, 93)]
    return out


LEAD = A_LEAD + at(A_LEAD, 32) + at(B_LEAD, 64) + at(A_LEAD, 128) + at(d_lead(), 160)
LEAD_C = [(96 + b * 4 + k, .25, p) for b in range(0, 6, 2) for k, p in ((0, 74), (.25, 74), (.5, 75), (.75, 74))]


def low_root(n, base=38):  # D2 = 38 .. C#3
    return base + (C.ROOT[n] - 2) % 12


# ---- the riff: the grinding scrap figure under every bar (sixteenths on the root; +1 = the chromatic grind)
RIFF = [0, None, 0, 1, 0, None, 3, 0, None, 0, 1, None, 0, 6, 5, 1]
RIFF_C = [0, None, None, 0, 1, None, 0, None, None, 0, 1, 0, None, 3, 1, None]  # half-time: gaps for the chomps


def riff(prog=SONG, power=True, vel=112):
    out, grind = [], []
    for st, ln, n in C.chords_at(prog):
        bar = int(st // 4)
        r = low_root(n)
        pat = RIFF_C if section(bar) == "C" else RIFF
        if section(bar) == "B":  # B: the riff opens into gallops (8th + two 16ths) so the lead's long notes breathe
            pat = [0, None, 0, 0] * 4
        for k, d in enumerate(pat):
            if d is None:
                continue
            ps = (r + d, r + d + 7, r + d + 12) if power else (r + d,)
            out += [(st + k * .25, .22, p, vel - (0 if k % 4 == 0 else 14)) for p in ps]
            if d == 1:
                grind.append((st + k * .25, .25, r + d + 24, 92))
    return out, grind


def fuzz_notes(prog=SONG):
    r, _ = riff(prog, False, 110)
    return [(b, l, p - 12, v) for b, l, p, v in r]


def bass_sub(prog=SONG):
    return [(st, ln * .97, low_root(n, 26), 90) for st, ln, n in C.chords_at(prog)]


def stabs(prog=SONG, vel=110):
    """Brass stabs: on the and of 1 and the and of 3 in A; held swells in B; with the chomps in C; quarters in D."""
    out = []
    for st, ln, n in C.chords_at(prog):
        bar = int(st // 4)
        ps = C.voicing(n, 0, 62) + [C.voicing(n, 0, 62)[0] + 12]
        hits = {"A": ((.5, .3), (2.5, .3), (3.5, .4)), "B": ((0, 1.8), (2, 1.8)), "C": ((1, .3), (3, .3)),
                "D": ((0, .4), (1, .4), (2, .4), (3, .4))}[section(bar)]
        out += [(st + k, l, p, vel - (20 if l > 1 else 0)) for k, l in hits for p in ps]
    return out


def choir(prog=SONG, vel=100):
    return [(st, ln * .98, p, vel) for st, ln, n in C.chords_at(prog)
            for p in C.voicing(n, 0, 57) + [C.voicing(n, 0, 57)[0] + 12]]


def harmony(notes, shift=12):
    """A diatonic third below the lead (D natural minor; C# goes to A), an octave up."""
    scale = [2, 4, 5, 7, 9, 10, 0]
    out = []
    for b, l, p in notes:
        pc = p % 12
        q = p - 4 if pc not in scale else p - (pc - scale[(scale.index(pc) - 2) % 7]) % 12
        out.append((b, l, q + shift))
    return out


def drums(level):
    """kit:band. P1: kick 1, the a of 1, the and of 2, 3, the and of 3; snare 2 and 4; eighth hats; crash each
    section and every four bars. B: sixteenth hats and a double-kick burst on beat 4. C: half time (snare on 3),
    china quarters. D: snare quarters, then eighths, then a sixteenth roll into the loop.
    P2: double-kick bursts on 2 and 4, ride on the eighths, toms in the fills. P3: double kick on every sixteenth
    (not in C), a d-beat (snare on every off-beat eighth), crash every bar, china on 2 and 4."""
    out = []
    for bar in range(BARS):
        o, s, i = bar * 4, section(bar), bar % 8
        kicks = [0, .75, 1.5, 2, 2.5]
        if s == "C":
            kicks = [0, .75, 1.5, 3.5] if level == 1 else [0, .25, .75, 1.5, 1.75, 3.5, 3.75]
        elif level >= 2:
            kicks += [1.25, 1.5, 1.75, 3.25, 3.5, 3.75]
        if s == "B" and level == 1:
            kicks += [3, 3.25, 3.5, 3.75]
        if level == 3 and s != "C":
            kicks = [k * .25 for k in range(16)]
        out += [(o + k, .15, 36, 118 if k in (0, 2) else (100 if level < 3 else 92)) for k in sorted(set(kicks))]
        if s == "C":
            out += [(o + 2, .2, 38, 124)] + [(o + k, .5, 52, 96) for k in range(4)]
        elif s == "D":
            n = 4 if i < 4 else (8 if i < 7 else 16)
            out += [(o + k * 4 / n, .1, 38, 90 + int(30 * (i * 4 + k * 4 / n) / 32)) for k in range(n)]
        elif level == 3:
            out += [(o + k + .5, .15, 38, 112) for k in range(4)] + [(o + 1, .2, 38, 122), (o + 3, .2, 38, 124)]
        else:
            out += [(o + 1, .2, 38, 118), (o + 3, .2, 38, 122)]
        if s != "C":
            if level >= 2:
                out += [(o + k * .5, .2, 51, 92 if k % 2 == 0 else 76) for k in range(8)]
                out += [(o + k * .25, .08, 42, (70, 48, 60, 48)[k % 4]) for k in range(16)]
            elif s == "B":
                out += [(o + k * .25, .1, 42, (94, 58, 76, 58)[k % 4]) for k in range(16)]
            else:
                out += [(o + k * .5, .1, 42, 94 if k % 2 == 0 else 70) for k in range(8)]
        if level == 3 and s != "C":
            out += [(o + 1, .3, 52, 100), (o + 3, .3, 52, 100)]
        if bar in STARTS or bar % 4 == 0 or level == 3:
            out += [(o, 1.5, 49 if bar % 2 == 0 else 57, 118)]
        if i == 7 and s != "D":  # fills into the next section
            if level == 1:
                out += [(o + 3 + k * .25, .15, (50, 48, 45, 43)[k], 110) for k in range(4)]
            else:
                out += [(o + 2 + k * .25, .15, (38, 50, 50, 48, 48, 45, 45, 43)[k], 100 + 3 * k) for k in range(8)]
    return out


# ---- Scrapjaw sounds made here: f(notes [(start s, length s, pitch, vel)], total s) -> (2, n)
def _lp(x, hi, order=2):
    return sosfilt(butter(order, hi, "lowpass", fs=SR, output="sos"), x)


def fuzz_bass(ns, total):
    """A distorted bass: saw + square + a sine an octave down, driven hard (tanh) and rolled off above 2.8 kHz."""
    out = np.zeros((2, int(total * SR)), np.float32)
    for t, l, p, v in ns:
        n = int((l + .03) * SR)
        tt = np.arange(n) / SR
        ph = (hz(p) * tt) % 1
        x = (2 * ph - 1) + .5 * np.sign(np.sin(2 * np.pi * ph)) + .8 * np.sin(np.pi * hz(p) * tt)
        env = np.minimum(1, tt / .003) * np.clip((l + .03 - tt) / .03, 0, 1)
        _place(out, _lp(np.tanh(3.5 * x), 2800) * env, t, v)
    return out


def jaw(ns, total):
    """The hydraulic jaw: a hiss of air closing down (band-passed noise falling 4 kHz -> 600 Hz), a clamp thud and a
    short metal ring at the end."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(97)
    for t, l, p, v in ns:
        n = int((l + .25) * SR)
        tt = np.arange(n) / SR
        noise = rng.standard_normal(n)
        hiss = np.zeros(n)
        for j in range(0, n, 512):
            c = 600 + 3400 * np.exp(-tt[j] / (l * .5))
            seg = _bp(noise[max(0, j - 1024):j + 512], c * .6, c * 1.6)
            hiss[j:j + 512] = seg[-len(hiss[j:j + 512]):]
        hiss *= np.minimum(1, tt / .01) * np.clip((l - tt) / .03, 0, 1) * .7
        k = int(l * SR)
        tk = tt[:n - k]
        clamp = (np.sin(2 * np.pi * np.cumsum(50 + 90 * np.exp(-tk / .015)) / SR) * np.exp(-tk / .06)
                 + (np.sin(2 * np.pi * hz(p) * tk) + .7 * np.sin(2 * np.pi * hz(p) * 2.41 * tk)) * np.exp(-tk / .05) * .5)
        hiss[k:] += clamp
        _place(out, hiss, t, v, rng.uniform(-.3, .3))
    return out


def grinder(ns, total):
    """Scrap grinding: noise rattled at 45 Hz through a resonant band on the note, sparks of high noise on top."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(101)
    for t, l, p, v in ns:
        n = int(l * SR)
        tt = np.arange(n) / SR
        f = hz(p)
        x = _bp(rng.standard_normal(n), f * .85, f * 1.2, 2) * 3 * (.55 + .45 * np.sign(np.sin(2 * np.pi * 45 * tt)))
        x += _bp(rng.standard_normal(n), 5000, 11000) * .3 * rng.random(n) ** 4
        _place(out, x * np.minimum(1, tt / .004) * np.clip((l - tt) / .02, 0, 1), t, v, rng.uniform(-.6, .6))
    return out


def laser(ns, total):
    """The eye laser: a buzzing square falling two octaves with a fast 32 Hz wobble."""
    out = np.zeros((2, int(total * SR)), np.float32)
    for t, l, p, v in ns:
        n = int(l * SR)
        tt = np.arange(n) / SR
        f = hz(p) * 2 ** (-2 * tt / l) * (1 + .03 * np.sin(2 * np.pi * 32 * tt))
        x = np.tanh(4 * np.sin(2 * np.pi * np.cumsum(f) / SR))
        _place(out, _bp(x, 300, 7000) * np.minimum(1, tt / .005) * (1 - tt / l) ** 1.5, t, v)
    return out


def metal(level):
    """Anvils on the and of 2 and 4 (P3 also on each 16th pickup), a clank on 1 of every other bar, the jaw on beat
    4 of every second bar (on 2 and 4 in C, the chomps), a servo whirr into each section."""
    a, c, j, s = [], [], [], []
    for bar in range(BARS):
        o, sct = bar * 4, section(bar)
        a += [(o + 1.5, .1, 86, 86), (o + 3.5, .1, 89, 82)] + ([(o + 3.75, .1, 93, 72)] if level == 3 else [])
        if bar % 2 == 0:
            c += [(o, .2, 62, 100)]
        if sct == "C":
            j += [(o + 1, .35, 74, 110), (o + 3, .35, 74, 110)]
        elif bar % 2 == 1:
            j += [(o + 3, .5, 74, 96)]
        if bar % 8 == 7:
            s += [(o + 2, 2, 50, 92)]
    return a, c, j, s


def fight(level):
    lead_v = {1: 106, 2: 110, 3: 114}[level]
    rf, gr = riff()
    a, c, j, s = metal(level)
    parts = [
        ("synth:chip_pulse", nv(LEAD + LEAD_C, lead_v), -13),
        ("synth:saw_lead", nv(LEAD, lead_v - 14, -12), -13),
        (fuzz_bass, fuzz_notes(), -8),
        ("synth:sub_bass", bass_sub(), -17),
        ("gm:distortion_guitar", rf, -6),
        (grinder, gr, -4),
        (anvil, a, -9), (clank, c, -5), (jaw, j, -9), (servo, s, -13),
        ("kit:band", drums(level), 0)]
    if level >= 2:
        parts += [
            ("sfz:egtr_drive", rf, -20),
            ("gm:brass_section", stabs(), -5),
            ("synth:pluck", BY.arp16(SONG, 62, 60), -20),
            ("gm:overdrive_guitar", nv([n for n in LEAD if n[0] >= 64], 100), -16)]
    if level == 3:
        parts += [
            ("gm:choir", choir(), -12),
            ("synth:brass_stab", stabs(vel=106), -11),
            ("synth:chip_square", nv(harmony(A_LEAD + at(A_LEAD, 32) + at(A_LEAD, 128)), 92), -24),
            ("gm:timpani", [(b * 4 + k, .5, low_root(SONG[b], 38), 118) for b in range(BARS) for k in (0, 2)
                            if section(b) != "C"] + [(b * 4 + k, .5, 38, 120) for b in range(24, 32) for k in (1, 3)], -6),
            ("gm:orchestra_hit", [(b * 4, .5, 62 + (C.ROOT[SONG[b]] - 2) % 12, 118) for b in STARTS], -9),
            (laser, [(b * 4 + 2, 1.2, 96, 90) for b in range(BARS) if b % 4 == 2], -20),
            (riser, [(7 * 4, 4, 50, 90), (23 * 4, 4, 50, 90), (44 * 4, 16, 50, 104)], -13)]
    return parts


def wake():
    """Scrapjaw Wake (4.0 s, seconds at 60 BPM): a sub drone, the servo powering up, jaw hisses, anvils and the
    riff's grind stutter speeding up with a snare roll and a riser into the roar hit at 3.35 s (boom, orchestra hit,
    D power chord, choir, crash, a laser and the jaw slamming), ringing to 4 s."""
    hit = 3.35
    acc, t, gap = [], 0.0, .32
    while t < hit - .04:
        acc.append(t)
        t += gap
        gap = max(.05, gap * .8)
    grind = [(x, .08, 38 + (1 if k % 3 == 2 else 0), 84 + min(40, 3 * k)) for k, x in enumerate(acc)]
    parts = [
        ("synth:sub_bass", [(0, hit, 26, 70)], -15),
        (clank, [(0, .2, 62, 120)] + [(x, .1, 64, 70 + min(50, 4 * k)) for k, x in enumerate(acc[::2])], -7),
        (servo, [(.2, 1.4, 38, 90), (1.7, 1.5, 45, 110)], -12),
        (jaw, [(.9, .45, 74, 100), (2.2, .35, 74, 110), (hit, .4, 74, 127)], -8),
        (anvil, [(x, .1, 86 + k % 5, 70 + min(50, 4 * k)) for k, x in enumerate(acc)], -15),
        ("gm:distortion_guitar", [(x, l, p + d, v) for x, l, p, v in grind for d in (0, 7)], -13),
        (fuzz_bass, [(x, l, p - 12, v) for x, l, p, v in grind], -13),
        ("kit:band", [(2.0 + 1.3 * (k / 16) ** .8, .05, 38, 50 + 4 * k) for k in range(16)]
         + [(hit, .2, 36, 127), (hit, .2, 38, 126), (hit, 1, 49, 127), (hit, 1, 52, 120)], -4),
        (riser, [(1.2, hit - 1.2, 50, 110)], -14),
        (boom, [(hit, .9, 38, 127)], -2),
        ("gm:orchestra_hit", [(hit, .5, p, 127) for p in (50, 62)], -5),
        ("gm:distortion_guitar", [(hit, .65, p, 124) for p in (38, 45, 50)], -6),
        ("gm:brass_section", [(hit, .65, p, 124) for p in (50, 57, 62, 65)], -4),
        ("gm:choir", [(hit, .65, p, 116) for p in (50, 57, 62, 65, 69)], -8),
        (laser, [(hit + .05, .55, 100, 110)], -12)]
    return 4.0, parts, hit


TITLES = {"musicFight_v3": "Scrapjaw Rampage 1", "musicFight2_v3": "Scrapjaw Rampage 2",
          "musicFight3_v3": "Scrapjaw Rampage 3", "stingAwakened_v3": "Scrapjaw Wake"}
DESC = {
    "musicFight_v3": "Scrapjaw Rampage 1 (phase 1), 168 BPM D minor: the grinding hook (D D Eb D, up to C, falling "
                     "answer) on chip lead + saw over a distorted guitar/fuzz bass riff with a chromatic grind, kick "
                     "on five 8ths a bar, anvils, clanks, hydraulic jaw hisses; B = second intensity (Gm/Eb, gallops, "
                     "16th hats), C = half-time grind breakdown with jaw chomps, D = climbing build into the loop.",
    "musicFight2_v3": "Scrapjaw Rampage 2 (phase 2): phase 1 plus double-kick bursts and ride, a second rhythm "
                      "guitar, brass stabs, 16th pluck arps, an overdriven guitar doubling the B/C/D lead, tom fills.",
    "musicFight3_v3": "Scrapjaw Rampage 3 (phase 3 + sudden death): continuous double kick, d-beat snare, crashes "
                      "every bar, choir, synth brass, a chip harmony, timpani, orchestra hits, eye-laser zaps, risers.",
    "stingAwakened_v3": "Scrapjaw Wake (4.0 s): servo power-up, jaw hisses, anvils and the riff's grind speeding up "
                        "with a snare roll and riser into the roar hit at 3.35 s (boom, orchestra hit, D power chord, "
                        "brass, choir, crash, laser)."}


def solo(name):
    """Each part's loudness alone (same per-part gain the mix uses), for balancing."""
    parts = fight(int(name[10]) if name[10].isdigit() else 1)
    spb, beats = 60 / BPM, BARS * 4
    total = beats * spb * 3 + 3.0
    a = int(round(beats * spb * SR))
    rng = np.random.default_rng(1)
    for inst, notes, gain in parts:  # the per-part step of cozy_music.render, measured before the mix is levelled
        ns = [(b * spb, max(0.05, l * spb), p, v) for b, l, p, v in notes]
        ns += [(t + k * beats * spb, l, p, v) for k in (1, 2) for t, l, p, v in ns]
        if callable(inst):
            y = np.asarray(inst(ns, total), np.float32)
        elif inst.startswith("gm:"):
            bn = [(b + k * beats, l, p, v) for k in (0, 1, 2) for b, l, p, v in notes]
            y = C.R.render_track(C.Track(inst, "lead", inst[3:], bn), BPM, total, rng)
        else:
            y = np.asarray(C.I.render(C.K.register(inst), ns, total, rng), np.float32)
            y = np.stack([y, y]) if y.ndim == 1 else y
        y = y / (np.abs(y).max() or 1) * 10 ** (gain / 20) * .5
        print(inst if isinstance(inst, str) else inst.__name__, gain, round(float(loudness(y[:, a:2 * a])), 1),
              flush=True)


if __name__ == "__main__":
    if "--solo" in ARGS:
        solo(ARGS["--solo"])
        sys.exit()
    infos = []
    for lv in (1, 2, 3):
        name = f"musicFight{'' if lv == 1 else lv}_v3"
        if ONLY and name not in ONLY:
            continue
        parts = fight(lv)
        y = render_loop(parts, BPM, BARS * 4)
        tmp = OUT / f".{name}.tmp.ogg"
        write_audio(y, tmp)
        tmp.replace(OUT / f"{name}.ogg")
        C.midi(parts, BPM, 4, OUT / f"{name}.mid")
        _, pk, jump = C.check(y, True)
        infos.append({"name": name, "title": TITLES[name], "kind": "music", "bpm": BPM,
                      "seconds": round(y.shape[1] / SR, 3), "samples": int(y.shape[1]), "loop": True,
                      "loop_jump": jump, "loop_jump_ogg": ogg_jump(OUT / f"{name}.ogg"),
                      "lufs": round(float(loudness(y)), 1), "peak_db": pk, "desc": DESC[name]})
        print(infos[-1], flush=True)
    if not ONLY or "stingAwakened_v3" in ONLY:
        name = "stingAwakened_v3"
        secs, parts, hit = wake()
        y = finish_shot(C.render(parts, 60, secs, False, -16), secs, -1.0, mono=False, fade=0.1)
        y = level_shot(y, -12.0)
        write_audio(y, OUT / f".{name}.tmp.ogg")
        (OUT / f".{name}.tmp.ogg").replace(OUT / f"{name}.ogg")
        C.midi(parts, 60, 4, OUT / f"{name}.mid")
        _, pk, _ = C.check(y, False)
        env = np.abs(y).max(axis=0)
        infos.append({"name": name, "title": TITLES[name], "kind": "sting", "bpm": None,
                      "seconds": round(y.shape[1] / SR, 2), "loop": False, "loop_jump": None,
                      "lufs": round(float(loudness(y)), 1), "peak_db": pk, "desc": DESC[name], "hit_at": hit,
                      "peak_at": round(float(np.argmax(env) / SR), 2)})
        print(infos[-1], flush=True)
    path = OUT / "info.json"
    info = json.loads(path.read_text()) if path.exists() else []
    new = {i["name"]: i for i in infos}
    info = [new.pop(i["name"], i) for i in info] + list(new.values())
    path.write_text(json.dumps(info, indent=1))
    BY.TITLES.update(TITLES)
    (OUT / "index.html").write_text(BY.page(info), encoding="utf-8")
