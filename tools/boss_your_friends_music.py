"""Boss Your Friends (Roblox party game): the music brief in requests/BossYourFriends.md (v2), research notes in
docs/BOSS_MUSIC_NOTES.md. Its own sound: E minor scrap-metal boss rock at 144 BPM, a chip/saw arcade lead on one
original 2-bar boss hook (E E G E D E B | C D E G A G F# D), a rock kit with synthesized anvil / clank / servo
percussion, and every cue built on the hook's head.
- musicLobby "Scrapyard Lounge": E dorian funk at 96 BPM, 24 bars (60 s), seamless.
- musicFight / musicFight2 / musicFight3 "Boss Rush 1-3": three stems of ONE song (same key, tempo, 32 bars = 53.33 s,
  same loop point) that escalate: P1 drums, bass, chip lead, arps, clanks; P2 + chugging distorted guitar, brass stabs,
  lead doubled; P3 + choir, synth-brass stabs, a harmony an octave up, double kick, timpani and crashes.
- stingAwakened (14 s, the hatch-slam hit at 12.0 s), stingDodgersWin, stingBossWins, stingDisasterAlarm: play once.
Renders through tools/cozy_music.py into listening/boss-your-friends/ (.ogg, .mid, info.json, index.html).
Usage: python tools/boss_your_friends_music.py [--only=name,...]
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
from goo_lab_music import _pan, hz  # noqa: E402

from mouthmixer.arrange.render import write_audio  # noqa: E402

SR = C.SR
OUT = Path(__file__).resolve().parents[1] / "listening" / "boss-your-friends"
ONLY = next((a[7:].split(",") for a in sys.argv[1:] if a.startswith("--only=")), None)
C.TONES.update({"Em": [4, 7, 11], "C": [0, 4, 7], "D": [2, 6, 9], "B": [11, 3, 6], "Am": [9, 0, 4], "G": [7, 11, 2],
                "Bm": [11, 2, 6], "Em7": [4, 7, 11, 2], "A7": [9, 1, 4, 7], "Cmaj7": [0, 4, 7, 11], "B7": [11, 3, 6, 9],
                "Dsus": [2, 7, 9], "E": [4, 8, 11], "A": [9, 1, 4], "F": [5, 9, 0], "Bb": [10, 2, 5]})
C.ROOT.update({"Em": 4, "C": 0, "D": 2, "B": 11, "Am": 9, "G": 7, "Bm": 11, "Em7": 4, "A7": 9, "Cmaj7": 0, "B7": 11,
               "Dsus": 2, "E": 4, "A": 9, "F": 5, "Bb": 10})

def at(notes, offset):  # a part (3- or 4-tuples) moved later by `offset` beats
    return [(n[0] + offset,) + tuple(n[1:]) for n in notes]


# ---- the boss hook (2 bars) and the song (32 bars: A 8, A' 8, B 8, A 8)
HEAD = [(0, .5, 76), (.5, .25, 76), (.75, .75, 79), (1.5, .5, 76), (2, .5, 74), (2.5, .5, 76), (3, 1, 71)]
HOOK = HEAD + [(4, .5, 72), (4.5, .5, 74), (5, .5, 76), (5.5, .5, 79), (6, .75, 81), (6.75, .25, 79), (7, .5, 78),
               (7.5, .5, 74)]
HOOK2 = HEAD + [(4, .5, 72), (4.5, .5, 74), (5, .5, 76), (5.5, .5, 79), (6, 1.5, 83), (7.5, .5, 81)]
END_A = [(0, .5, 81), (.5, .5, 79), (1, .5, 76), (1.5, .5, 74), (2, 1, 76), (3, .5, 71), (3.5, .5, 74),
         (4, 2, 76), (6, .5, 75), (6.5, .5, 78), (7, .5, 81), (7.5, .5, 83)]   # Am -> B, back to the hook
END_A2 = [(0, .5, 81), (.5, .5, 83), (1, .5, 84), (1.5, .5, 83), (2, 1, 81), (3, .5, 79), (3.5, .5, 81),
          (4, 1.5, 83), (5.5, .5, 81), (6, .5, 78), (6.5, .5, 75), (7, .5, 78), (7.5, .5, 83)]  # climbing into B
A = HOOK + at(HOOK2, 8) + at(HOOK, 16) + at(END_A, 24)
A2 = HOOK + at(HOOK2, 8) + at(HOOK, 16) + at(END_A2, 24)
B = [(0, 1.5, 79), (1.5, .5, 78), (2, 1, 76), (3, 1, 74), (4, 3, 78), (7, .5, 76), (7.5, .5, 78),
     (8, 1.5, 79), (9.5, .5, 81), (10, 1, 83), (11, 1, 78), (12, 3.5, 76), (15.5, .5, 79),
     (16, .5, 76), (16.5, .5, 79), (17, .5, 84), (17.5, .5, 83), (18, 1, 79), (19, 1, 76),
     (20, .5, 78), (20.5, .5, 81), (21, .5, 86), (21.5, .5, 84), (22, 2, 81),
     (24, .5, 83), (24.5, .5, 81), (25, .5, 78), (25.5, .5, 75), (26, 2, 78),
     (28, 2, 83), (30, .5, 81), (30.5, .5, 78), (31, .5, 75), (31.5, .5, 71)]
LEAD = A + at(A2, 32) + at(B, 64) + at(A, 96)
CH_A = ["Em", "C", "Em", "D", "Em", "C", "Am", "B"]
CH_B = ["C", "D", "Bm", "Em", "C", "D", "B", "B"]
SONG = CH_A + CH_A + CH_B + CH_A
BARS = len(SONG)
SECTIONS = (0, 8, 16, 24)  # bar numbers where sections start


def nv(notes, vel=100, shift=0):
    return [(b, l, p + shift, vel) for b, l, p in notes]


def low_root(n, base=28):  # E1 = 28 .. D#2
    return base + (C.ROOT[n] - 4) % 12


# ---- parts for the fight
def bass_drive(prog, vel=104):
    """Eighths on the root, the octave popped on the and of 2 and 4, a fifth leading into the next bar."""
    out = []
    for st, ln, n in C.chords_at(prog):
        r = low_root(n, 40)
        for k in range(int(ln * 2)):
            d = 12 if k in (3, 7) else (7 if k == 6 else 0)
            out.append((st + k * .5, .4, r + d, vel - (10 if k % 2 else 0)))
    return out


def sub(prog):
    return [(st, ln * .95, low_root(n), 92) for st, ln, n in C.chords_at(prog)]


def arp16(prog, low=64, vel=64, up=True):
    out = []
    for st, ln, n in C.chords_at(prog):
        ps = C.voicing(n, 0, low)
        seq = ps + [ps[0] + 12] + ([ps[1] + 12, ps[0] + 12] + ps[::-1][:-1] if up else ps[::-1])
        for k in range(int(ln * 4)):
            out.append((st + k * .25, .18, seq[k % len(seq)], vel - (12 if k % 2 else 0)))
    return out


def chug(prog, vel=110, sections=SECTIONS):
    """Palm-muted power-chord chugs (root + fifth + octave, E2 low): 8ths with a gallop (8th + two 16ths) on beat 4,
    a long open chord on each section's first bar downbeat."""
    out = []
    for i, (st, ln, n) in enumerate(C.chords_at(prog)):
        r = low_root(n, 40)
        pc = (r, r + 7, r + 12)
        bar = int(st // 4)
        if bar in sections:
            out += [(st, 1.5, p, vel + 6) for p in pc]
            ks = [(1.5, .4), (2, .4), (2.5, .4), (3, .25), (3.25, .25), (3.5, .4)]
        else:
            ks = [(k * .5, .3) for k in range(6)] + [(3, .25), (3.25, .25), (3.5, .4)]
        out += [(st + k, l, p, vel - (8 if (k * 2) % 2 else 0)) for k, l in ks for p in pc]
    return out


def brass_stabs(prog, vel=108, b_answer=True):
    """Big-band stabs: chord hits on the and of 1 and on 4 in the hook sections; in B, short answers after the lead's
    long notes (beats 3 and 3.5 of each bar)."""
    out = []
    for st, ln, n in C.chords_at(prog):
        bar = int(st // 4)
        ps = C.voicing(n, 0, 60) + [C.voicing(n, 0, 60)[0] + 12]
        hits = ((2.5, .4), (3, .6)) if 16 <= bar < 24 and b_answer else ((.5, .3), (3, .3), (3.5, .5))
        out += [(st + k, l, p, vel) for k, l in hits for p in ps]
    return out


def choir(prog, vel=96):
    return [(st, ln * .98, p, vel) for st, ln, n in C.chords_at(prog) for p in C.voicing(n, 0, 55) + [C.voicing(n, 0, 55)[0] + 12]]


def harmony(notes, shift=12):
    """A diatonic third below the lead (E natural minor, with D# over B), played an octave up."""
    scale = [4, 6, 7, 9, 11, 0, 2]
    out = []
    for b, l, p in notes:
        pc = p % 12
        if pc not in scale:
            out.append((b, l, p - 4 + shift))
            continue
        i = scale.index(pc)
        q = p - ((pc - scale[(i - 2) % 7]) % 12)
        out.append((b, l, q + shift))
    return out


def fight_drums(level):
    """kit:band. P1: kick 1, the and of 2, 3; snare 2 and 4; eighth hats; crash on each section; a tom fill into
    each section. P2: sixteenth hats, kick also on the and of 3, a snare fill. P3: double-kick sixteenths in the last
    two bars of each section, ride bell on the off-beats, crash every two bars, a snare roll into the loop."""
    out = []
    for bar in range(BARS):
        o = bar * 4
        kicks = [0, 1.5, 2] + ([2.5] if level >= 2 else [])
        if level == 3 and bar % 8 == 6:  # a double-kick burst before each section's fill bar
            kicks = [k * .25 for k in range(16)]
        out += [(o + k, .2, 36, 116 if k in (0, 2) else 98) for k in kicks]
        out += [(o + 1, .2, 38, 116), (o + 3, .2, 38, 120)]
        if level == 1:
            out += [(o + k * .5, .1, 42, 88 if k % 2 == 0 else 66) for k in range(8)]
        else:
            out += [(o + k * .25, .1, 42, (92, 56, 74, 56)[k % 4]) for k in range(16)]
        if level == 3:
            out += [(o + k + .5, .2, 53, 84) for k in range(4)]
        crash = bar in SECTIONS or (level == 3 and bar % 2 == 0)
        if crash:
            out += [(o, 1.5, 49 if bar % 4 == 0 else 57, 112)]
        if bar % 8 == 7:  # the fill into the next section (bar 31 fills into bar 0: the loop point)
            if level == 1:
                out += [(o + 3 + k * .25, .2, (50, 48, 45, 43)[k], 104) for k in range(4)]
            elif level == 2:
                out += [(o + 2 + k * .25, .2, (38, 38, 50, 50, 48, 48, 45, 43)[k], 96 + 2 * k) for k in range(8)]
            else:
                out += [(o + 2 + k * .125, .1, 38, 70 + 3 * k) for k in range(16)]
    return out


# ---- scrap-metal sounds made here: f(notes [(start s, length s, pitch, vel)], total s) -> (2, n)
def _bp(x, lo, hi, order=2):
    return sosfilt(butter(order, [lo, min(hi, SR / 2 - 100)], "bandpass", fs=SR, output="sos"), x)


def _place(out, x, t, v, pan=0.0):
    i = int(t * SR)
    m = min(len(x), out.shape[1] - i)
    if m > 0 and i >= 0:
        out[:, i:i + m] += _pan(x[:m], pan) * (v / 127)


def anvil(ns, total):
    """An anvil / scrap-plate hit: inharmonic partials (1, 2.76, 5.40, 8.93 of the note) ringing short, the high
    ones dying first, a click on the strike."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(81)
    n = int(0.5 * SR)
    tt = np.arange(n) / SR
    for t, l, p, v in ns:
        f = hz(p)
        x = sum(a * np.sin(2 * np.pi * f * r * tt + rng.uniform(0, 6)) * np.exp(-tt / d)
                for r, a, d in ((1, 1, .18), (2.76, .7, .09), (5.40, .45, .05), (8.93, .3, .03)))
        x = x + rng.standard_normal(n) * np.exp(-tt / .0015) * .6
        _place(out, x * np.minimum(1, (l + .25 - tt).clip(0) / .02), t, v, rng.uniform(-.5, .5))
    return out


def clank(ns, total):
    """A heavy scrap clank: a metal-band noise burst plus two detuned rings and a low thud (the mech's footfall)."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(83)
    n = int(0.35 * SR)
    tt = np.arange(n) / SR
    for t, l, p, v in ns:
        f = hz(p)
        noise = _bp(rng.standard_normal(n), 1200, 6000) * np.exp(-tt / .02)
        ring = (np.sin(2 * np.pi * f * tt) + .8 * np.sin(2 * np.pi * f * 1.47 * tt)) * np.exp(-tt / .07) * .5
        thud = np.sin(2 * np.pi * np.cumsum(55 + 80 * np.exp(-tt / .02)) / SR) * np.exp(-tt / .08)
        _place(out, noise * 1.4 + ring + thud * .9, t, v, rng.uniform(-.3, .3))
    return out


def servo(ns, total):
    """A mech servo whirr: a buzzy tone gliding up a fifth over the note through a narrow band, with ratchet ticks."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(87)
    for t, l, p, v in ns:
        n = int(l * SR)
        tt = np.arange(n) / SR
        k = tt / max(l, 1e-3)
        ph = np.cumsum(hz(p + 7 * k)) / SR % 1
        buzz = _bp((2 * ph - 1) + .3 * np.sign(np.sin(2 * np.pi * ph)), 300, 3000)
        ticks = np.zeros(n)
        for j in range(int(l * 40)):
            i = int(j / 40 * SR)
            m = min(200, n - i)
            ticks[i:i + m] += rng.standard_normal(m) * np.exp(-np.arange(m) / 30)
        env = np.minimum(1, tt / .03) * np.minimum(1, (l - tt) / .05).clip(0)
        _place(out, (buzz * .6 + ticks * .3) * env, t, v, rng.uniform(-.6, .6))
    return out


def riser(ns, total):
    """A riser: a saw sweeping up two octaves under band-passed noise that opens up, both swelling."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(89)
    for t, l, p, v in ns:
        n = int(l * SR)
        tt = np.arange(n) / SR
        k = tt / l
        ph = np.cumsum(hz(p + 24 * k ** 1.4)) / SR % 1
        tone = (2 * ph - 1) * 0.3
        noise = rng.standard_normal(n)
        y = np.zeros(n)
        for j in range(0, n, 1024):
            c = 600 + 8000 * k[j] ** 1.5
            y[j:j + 1024] = _bp(noise[max(0, j - 2048):j + 1024], c * .6, c * 1.5)[-len(y[j:j + 1024]):]
        x = (tone + y * 0.6) * k ** 2 * np.minimum(1, (l - tt) / 0.01)
        _place(out, x, t, v)
    return out


def boom(ns, total):
    """A cinematic impact: a sub sine dropping from the note to 30 Hz over 1.5 s, a noise crack, a long metal ring."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(91)
    for t, l, p, v in ns:
        n = int(l * SR)
        tt = np.arange(n) / SR
        f = 30 + (hz(p) - 30) * np.exp(-tt / .25)
        subw = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / (l * .4))
        crack = _bp(rng.standard_normal(n), 200, 9000) * np.exp(-tt / .04)
        ring = sum(np.sin(2 * np.pi * 180 * r * tt) * np.exp(-tt / d) for r, d in ((1, 1.2), (2.76, .6), (5.4, .3))) * .15
        x = (subw * 1.3 + crack * .9 + ring) * np.minimum(1, (l - tt) / .05).clip(0)
        _place(out, x, t, v)
    return out


def siren(ns, total):
    """A two-tone alarm: a square-ish tone switching between the note and a fourth up 4 times a second, with a
    slight upward bend on each tone, through a horn-like band."""
    out = np.zeros((2, int(total * SR)), np.float32)
    for t, l, p, v in ns:
        n = int(l * SR)
        tt = np.arange(n) / SR
        step = (tt * 4).astype(int) % 2
        frac = (tt * 4) % 1
        f = hz(p) * np.where(step, 2 ** (5 / 12), 1) * (1 + .02 * frac)
        ph = np.cumsum(f) / SR
        x = np.tanh(3 * np.sin(2 * np.pi * ph)) + .3 * np.sin(4 * np.pi * ph)
        x = _bp(x, 400, 4000) * np.minimum(1, tt / .01) * np.minimum(1, (l - tt) / .08).clip(0)
        _place(out, x, t, v)
    return out


def fight_clanks(level):
    """Anvils on the off-beats of 2 and 4 (and 16th pickups in P3), a clank on 1 of every other bar, a servo whirr
    into each section."""
    a, c, s = [], [], []
    for bar in range(BARS):
        o = bar * 4
        a += [(o + 1.5, .1, 84, 84), (o + 3.5, .1, 88, 80)]
        if level == 3:
            a += [(o + 3.75, .1, 91, 70)]
        if bar % 2 == 1:
            c += [(o, .2, 64, 96)]
        if bar % 8 == 7:
            s += [(o + 2, 2, 52, 90)]
    return a, c, s


def fight(level):
    lead_v = {1: 104, 2: 108, 3: 112}[level]
    a, c, s = fight_clanks(level)
    parts = [
        ("synth:chip_pulse", nv(LEAD, lead_v), -11),
        ("synth:saw_lead", nv(LEAD, lead_v - 14, -12), -13),
        ("synth:pluck", arp16(SONG, 64, 62), -19),
        ("sfz:bass_finger", bass_drive(SONG), -9),
        ("synth:sub_bass", sub(SONG), -17),
        (anvil, a, -10), (clank, c, -6), (servo, s, -12),
        ("kit:band", fight_drums(level), 0)]
    if level >= 2:
        parts += [
            ("sfz:egtr_drive", chug(SONG), -17),
            ("gm:brass_section", brass_stabs(SONG), -5),
            ("gm:overdrive_guitar", nv(at(B, 64), 100), -13)]
    if level == 3:
        parts += [
            ("gm:choir", choir(SONG), -12),
            ("synth:brass_stab", brass_stabs(SONG, 104, False), -10),
            ("synth:chip_square", nv(harmony(LEAD, 12), 92), -20),
            ("gm:timpani", [(b * 4, 1, low_root(SONG[b], 40), 118) for b in range(BARS) if b % 2 == 0], -5),
            ("gm:orchestra_hit", [(b * 4, .5, 64 + (C.ROOT[SONG[b]] - 4) % 12, 116) for b in SECTIONS], -9),
            (riser, [(7 * 4, 4, 52, 90), (23 * 4, 4, 52, 90), (31 * 4, 4, 52, 100)], -15)]
    return parts


# ---- the lobby: Scrapyard Lounge, E dorian funk, 96 BPM, 24 bars
LOUNGE_CH = ["Em7", "A7", "Em7", "A7", "Em7", "A7", "Cmaj7", "B7"] * 3
LOUNGE_MEL = (  # the hook's head relaxed and swung, an answer, then a tag
    [(0, .5, 76), (.5, .25, 76), (.75, .75, 79), (1.5, .5, 76), (2, .5, 74), (2.5, 1.5, 76)]
    + [(6, .5, 78), (6.5, .5, 79), (7, 1, 81)]
    + [(8, .5, 76), (8.5, .25, 76), (8.75, .75, 79), (9.5, .5, 76), (10, .5, 74), (10.5, 1.5, 71)]
    + [(14, .5, 73), (14.5, .5, 74), (15, 1, 76)]
    + [(16, .5, 79), (16.5, .5, 78), (17, .5, 76), (17.5, .5, 74), (18, 2, 76), (21, .5, 73), (21.5, .5, 74)]
    + [(24, 1.5, 76), (25.5, .5, 79), (26, 1, 83), (27, 1, 81), (28, 1, 78), (29, .5, 75), (29.5, 2.5, 78)])


def swing(notes, amt=0.12):
    return [(b + (amt if abs((b * 2) % 2 - 1) < 1e-6 else 0), l, p, v) for b, l, p, v in notes]


def slap(prog, vel=100):
    """A slap-bass groove: root (thumb) on 1, a ghost, the octave popped on the and of 2, root on 3, a seventh and
    the octave popping into 4."""
    out = []
    for st, ln, n in C.chords_at(prog):
        r = low_root(n, 40)
        for k, d, v in ((0, 0, 0), (.75, 0, -30), (1.5, 12, -6), (2, 0, -4), (2.75, 10, -12), (3.5, 12, -8)):
            out.append((st + k, .3, r + d, vel + v))
    return out


def funk_chops(prog, vel=82):
    out = []
    for st, ln, n in C.chords_at(prog):
        ps = C.voicing(n, 0, 62)
        out += [(st + k, .15, p, vel - (14 if k in (1.25, 3.25) else 0)) for k in (.5, 1.25, 1.5, 2.5, 3.25, 3.5)
                for p in ps]
    return out


def lounge():
    bars = len(LOUNGE_CH)
    mel = nv(LOUNGE_MEL, 92) + at(nv(LOUNGE_MEL, 96), 32) + at(nv(LOUNGE_MEL, 100, 12), 64)
    drums = []
    for bar in range(bars):
        o = bar * 4
        drums += [(o, .2, 36, 100), (o + 1.75, .2, 36, 70), (o + 2.5, .2, 36, 90)]
        drums += [(o + 1, .2, 38, 100), (o + 3, .2, 38, 104), (o + 2.25, .1, 38, 40), (o + 3.75, .1, 38, 36)]
        drums += [(o + k * .5, .1, 42, 80 if k % 2 == 0 else 60) for k in range(8)]
        if bar % 4 == 3:
            drums += [(o + 3.5, .4, 46, 80)]
        if bar % 8 == 0:
            drums += [(o, 1, 49, 84)]
    a = [(b * 4 + 3.5, .1, 86, 60) for b in range(bars)] + [(b * 4 + 1.75, .1, 91, 50) for b in range(0, bars, 2)]
    return (96, bars * 4, [
        ("sfz:rhodes", swing(nv(LOUNGE_MEL, 88) + at(nv(LOUNGE_MEL, 92), 32)), -8),
        ("synth:chip_pulse", swing(at(nv(LOUNGE_MEL, 90), 64)), -15),
        ("sfz:vibraphone", swing(at(nv(LOUNGE_MEL, 84), 32)), -12),
        ("sfz:rhodes", C.chords(LOUNGE_CH, "held", low=52, vel=48), -15),
        ("gm:funk_guitar", swing(funk_chops(LOUNGE_CH)), -8),
        ("gm:slap_bass", swing(slap(LOUNGE_CH)), -4),
        (anvil, swing(a), -12), (clank, [(b * 4, .2, 60, 70) for b in range(0, bars, 4)], -12),
        ("kit:disco", swing(drums), 0)],
        "Scrapyard Lounge: the boss hook's head relaxed into E dorian funk (Em7 A7, Cmaj7 B7) on rhodes, then "
        "vibraphone, then a chip lead an octave up; a slap-bass groove, clean funk guitar chops, a tight swung kit "
        "with ghost notes and little anvil pings.")


# ---- stings (seconds at 60 BPM): name -> (seconds, parts, LUFS, description, extra info)
def chord(t, l, ps, v):
    return [(t, l, p, v) for p in ps]


def stings():
    S = {}
    # Awakened: 14 s. 0-4 s low drone + slow clanks (parts arriving), 4-8 s the hook's head in slow motion on low
    # brass and choir with servo whirrs, 8-12 s accelerating clanks + timpani/snare roll + riser, 12.0 s the hatch
    # slam (boom, orchestra hit, crash, power chord, choir), ringing to 14 s.
    hit = 12.0
    slow = [(4 + b * .9, l * .9, p - 12) for b, l, p in HEAD]
    clk = [(t, .2, 60, 90) for t in (0.3, 1.6, 2.6, 3.4)]
    acc, t, gap = [], 8.0, .5
    while t < hit - .05:
        acc.append((t, .1, 84 + int((t - 8) * 2), 70 + int((t - 8) * 10)))
        t += gap
        gap = max(.07, gap * .86)
    S["stingAwakened"] = (14.0, [
        ("synth:sub_bass", [(0, 4, 28, 40), (4, 4, 28, 62), (8, hit - 8, 28, 90)], -17),
        ("gm:choir", chord(4, hit - 4, (40, 47, 52, 55), 70), -18),
        (clank, clk + [(hit, .3, 52, 127)], -6),
        (servo, [(1.0, 1.2, 40, 70), (4.2, 1.5, 43, 80), (6.3, 1.5, 47, 90), (9.5, 2.2, 52, 110)], -14),
        ("gm:brass_section", nv(slow, 100), -12), ("sfz:trombone", nv(slow, 100, -12), -14),
        (anvil, acc, -13),
        ("gm:timpani", [(8 + 4 * (k / 20) ** .75, .2, 40, 60 + 3 * k) for k in range(20)], -8),
        ("kit:band", [(10 + 2 * (k / 24) ** .7, .05, 38, int(40 + 3.5 * k)) for k in range(24)]
         + [(hit, .2, 36, 127), (hit, .2, 38, 124), (hit, 2, 49, 127), (hit, 2, 57, 120)], -4),
        (riser, [(8, hit - 8, 52, 110)], -11),
        (boom, [(hit, 2.0, 40, 127)], -3),
        ("gm:orchestra_hit", chord(hit, .6, (52, 64), 127), -6),
        ("sfz:egtr_drive", chord(hit, 1.8, (40, 47, 52), 120), -6),
        ("gm:choir", chord(hit, 1.8, (52, 59, 64, 67, 71), 115), -8),
        ("synth:chip_pulse", [(hit + .25 + k * .12, .1, p, 100) for k, p in enumerate((76, 76, 79, 76, 74, 76, 71))], -10)],
        -12.0,
        "Awakened (14 s): a low drone and scattered scrap clanks as the parts drift in, the boss hook's head in slow "
        "motion on low brass and trombone over a choir, servo whirrs, then anvil hits speeding up with a timpani and "
        "snare roll and a riser into the hatch slam at 12.0 s (sub boom, orchestra hit, crash, power chord, choir), "
        "a quick chip quote of the hook ringing out.", {"hit_at": hit})
    # Dodgers Win: 5 s, the hook's head in E major as a fanfare
    fan = [(.0, .2, 76), (.2, .12, 76), (.32, .28, 80), (.6, .2, 76), (.8, .2, 78), (1.0, .2, 80), (1.2, 1.6, 83)]
    S["stingDodgersWin"] = (5.0, [
        ("gm:brass_section", nv(fan, 116) + chord(1.2, 2.6, (52, 59, 64, 68, 71), 118), -3),
        ("sfz:trumpet", nv(fan, 116, 12), -7),
        ("synth:chip_pulse", nv(fan, 104, 12) + [(1.5 + k * .1, .1, (88, 92, 95, 100)[k % 4], 90) for k in range(14)], -9),
        ("sfz:egtr_drive", chord(1.2, 2.6, (40, 47, 52, 56), 116), -7),
        ("gm:choir", chord(1.2, 2.8, (64, 68, 71, 76), 104), -10),
        ("sfz:bass_finger", [(0, .5, 40, 110), (.6, .5, 42, 110), (1.2, 2.6, 40, 120)], -4),
        ("gm:timpani", [(1.2, 2, 40, 124)], -7),
        (anvil, [(1.2 + k * .2, .1, 88 + (k * 5) % 12, 80) for k in range(8)], -14),
        ("kit:band", [(0, .2, 36, 110), (.6, .2, 38, 110), (.8, .1, 38, 90), (1.0, .1, 38, 100), (1.2, .2, 36, 127),
                      (1.2, 2.5, 49, 127), (1.2, .2, 38, 122)], -4)], -12.0,
        "Dodgers Win: the boss hook's head turned major (E E G# E F# G# B) as a fanfare on brass, trumpet and chip "
        "lead, landing on a big E major chord with distorted guitar, choir, timpani, a crash and an anvil sparkle.",
        {})
    # Boss Wins: 5 s, heavy and cocky: low stomps on the hook's head, a smug brass "wah-wah", a final slam
    stomp = [(0, .25, 40), (.3, .12, 40), (.42, .3, 43), (.75, .25, 40), (1.0, .25, 38), (1.25, .25, 40), (1.5, .6, 35)]
    S["stingBossWins"] = (5.0, [
        ("sfz:egtr_drive", [(t, l, p + d, 120) for t, l, p in stomp for d in (0, 7, 12)]
         + chord(2.6, 2.2, (28, 35, 40, 43), 124), -4),
        ("sfz:bass_finger", nv(stomp, 116, -12) + [(2.6, 2.2, 28, 124)], -3),
        (clank, [(t, .2, 52, 120) for t, l, p in stomp] + [(2.6, .3, 48, 127)], -7),
        ("sfz:trombone", [(2.1, .2, 47, 110), (2.3, .25, 46, 108), (2.6, 1.6, 40, 118)], -6),
        ("gm:brass_section", chord(2.6, 2.0, (40, 47, 52, 55, 58), 120), -6),
        ("synth:chip_square", [(3.0 + k * .07, .06, 88 - k, 96) for k in range(16)], -12),
        (boom, [(2.6, 2.2, 36, 120)], -6),
        ("kit:band", [(t, .2, 36, 124) for t, l, p in stomp] + [(.75, .2, 38, 110), (1.5, .2, 38, 118),
                                                                 (2.6, .2, 36, 127), (2.6, .2, 38, 124), (2.6, 2.3, 57, 120)], -4)],
        -12.0,
        "Boss Wins: the hook's head stomped out on low power chords, bass, kick and scrap clanks, a smug trombone "
        "slide, then a heavy E minor (b5 on top) slam with a sub boom and a cheeky chip laugh tumbling down.", {})
    # Disaster Alarm: 3.5 s, two-tone siren + brass "dun-dun-DUN" + snare
    S["stingDisasterAlarm"] = (3.5, [
        (siren, [(0, 3.2, 69, 110)], -6),
        ("gm:brass_section", [(t, l, p + d, 120) for t, l, p in ((0, .25, 52), (.5, .25, 52), (1.0, 1.4, 53))
                              for d in (0, 7, 12)], -4),
        ("sfz:egtr_drive", [(t, l, p + d, 118) for t, l, p in ((0, .25, 40), (.5, .25, 40), (1.0, 1.4, 41))
                            for d in (0, 7, 12)], -6),
        ("synth:chip_pulse", [(1.0 + k * .125, .1, (77, 76)[k % 2], 100) for k in range(16)], -11),
        (anvil, [(t, .1, 86, 110) for t in (0, .5, 1.0, 1.5, 2.0)], -9),
        ("kit:band", [(0, .2, 36, 120), (0, .2, 38, 116), (.5, .2, 36, 120), (.5, .2, 38, 116), (1.0, .2, 36, 127),
                      (1.0, 2, 49, 124), (1.0, .2, 38, 124)] + [(1.5 + k * .25, .1, 38, 80) for k in range(6)], -4)],
        -12.0,
        "Disaster Alarm: a two-tone siren over brass and guitar hits (E, E, F: a menacing half step up) with anvils "
        "on each hit, a crash and a chip alarm trill.", {})
    # balance trims (dB per part, found by measuring each part's loudness in the mix): drums and the hit up, the
    # distorted guitar and chip lead down so they sit with the brass instead of over it
    trim = {"stingAwakened": {"sfz:egtr_drive": -8, "synth:chip_pulse": -8, "kit:band": 4, "boom": 3,
                              "gm:orchestra_hit": 4, "gm:timpani": 4, "gm:brass_section": 6, "sfz:trombone": 4},
            "stingDodgersWin": {"sfz:egtr_drive": -6, "synth:chip_pulse": -4, "sfz:trumpet": -2, "kit:band": 4,
                                "gm:choir": 2, "sfz:bass_finger": 2, "gm:timpani": 4},
            "stingBossWins": {"sfz:egtr_drive": -5, "synth:chip_square": -6, "sfz:bass_finger": 2, "kit:band": 4,
                              "gm:brass_section": 3, "sfz:trombone": 4, "boom": 3, "clank": 4},
            "stingDisasterAlarm": {"siren": -3, "sfz:egtr_drive": -6, "synth:chip_pulse": -5, "kit:band": 4,
                                   "gm:brass_section": 2, "anvil": 3}}
    for name, d in trim.items():
        secs, parts, target, desc, extra = S[name]
        parts = [(i, n, g + d.get(i if isinstance(i, str) else i.__name__, 0)) for i, n, g in parts]
        S[name] = (secs, parts, target, desc, extra)
    return S


def page(info):
    rows = "".join(
        f'<tr><td><b>{html.escape(i["name"])}</b> &middot; {html.escape(i["title"])}<br>'
        f'<span class="m">{html.escape(i["desc"])}</span></td>'
        f'<td>{i["seconds"]} s{", " + str(i["bpm"]) + " BPM" if i.get("bpm") else ""}{", loop" if i["loop"] else ""}'
        f'<br><span class="m">{i["lufs"]} LUFS, peak {i["peak_db"]} dBFS</span></td>'
        f'<td><audio controls{" loop" if i["loop"] else ""} preload="none" src="{html.escape(i["name"])}.ogg"></audio>'
        f'</td></tr>' for i in info)
    return ('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Boss Your Friends music</title>\n<style>:root{--bg:#f3f1ee;--fg:#1d1b19;--line:#d8d2ca;--m:#6f675e}'
            '@media (prefers-color-scheme:dark){:root{--bg:#171513;--fg:#ece6df;--line:#3a352f;--m:#a39a90}}'
            'body{font:15px/1.5 system-ui;background:var(--bg);color:var(--fg);max-width:960px;margin:24px auto;'
            'padding:0 16px}table{border-collapse:collapse;width:100%}td{border:1px solid var(--line);padding:8px;'
            'vertical-align:top}.m{color:var(--m);font-size:.9em}audio{width:260px;max-width:100%}</style>\n'
            '<h1>Boss Your Friends music</h1><p class="m">Loops at -14 LUFS; musicFight, musicFight2 and musicFight3 '
            'are stems of one song (same tempo, key, length, loop point). Stings play once.</p>\n<table>' + rows +
            '</table>\n')


TITLES = {"musicLobby": "Scrapyard Lounge", "musicFight": "Boss Rush 1", "musicFight2": "Boss Rush 2",
          "musicFight3": "Boss Rush 3", "stingAwakened": "Awakened", "stingDodgersWin": "Dodgers Win",
          "stingBossWins": "Boss Wins", "stingDisasterAlarm": "Disaster Alarm"}
FIGHT_DESC = {
    1: "Boss Rush 1 (phase 1): the 2-bar boss hook (E E G E D E B, then C D E G A G F# D) on a chip pulse lead doubled "
       "by a saw an octave down, A A' B A over Em C Em D / C D Bm Em; pluck arpeggios, a driving pick bass with sub, "
       "a rock kit with tom fills, anvil hits on the off-beats, scrap clanks and a servo whirr into each section.",
    2: "Boss Rush 2 (phase 2): phase 1 plus chugging palm-muted power chords with a gallop, big-band brass stabs "
       "(answers in the B section), an overdriven guitar doubling the B melody, sixteenth hats and a snare fill.",
    3: "Boss Rush 3 (phase 3 + sudden death): phase 2 plus choir chords, synth-brass stabs, a chip harmony a third "
       "below an octave up, timpani every two bars, orchestra hits and risers into the sections, double-kick "
       "bursts, a ride bell and crashes every two bars, a snare roll into the loop."}


def want(name):
    return ONLY is None or name in ONLY


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    old = {i["name"]: i for i in json.loads((OUT / "info.json").read_text())} if (OUT / "info.json").exists() else {}
    jobs = {"musicLobby": lounge()}
    for lv, nm in ((1, "musicFight"), (2, "musicFight2"), (3, "musicFight3")):
        jobs[nm] = (144, BARS * 4, fight(lv), FIGHT_DESC[lv])
    for name, (bpm, beats, parts, desc) in jobs.items():
        if not want(name):
            continue
        y = render_loop(parts, bpm, beats)
        tmp = OUT / f".{name}.tmp.ogg"
        write_audio(y, tmp)
        tmp.replace(OUT / f"{name}.ogg")
        C.midi(parts, bpm, 4, OUT / f"{name}.mid")
        _, pk, jump = C.check(y, True)
        old[name] = {"name": name, "title": TITLES[name], "kind": "music", "bpm": bpm, "seconds": round(y.shape[1] / SR, 3),
                     "samples": int(y.shape[1]), "loop": True, "loop_jump": jump,
                     "loop_jump_ogg": ogg_jump(OUT / f"{name}.ogg"), "lufs": round(float(loudness(y)), 1), "peak_db": pk,
                     "desc": desc}
        print(old[name], flush=True)
    for name, (secs, parts, target, desc, extra) in stings().items():
        if not want(name):
            continue
        y = finish_shot(C.render(parts, 60, secs, False, -16), secs, -1.0, mono=False, fade=0.12)
        y = level_shot(y, target, limit=name != "stingAwakened")  # the intro keeps its slam as the peak
        tmp = OUT / f".{name}.tmp.ogg"
        write_audio(y, tmp)
        tmp.replace(OUT / f"{name}.ogg")
        C.midi(parts, 60, 4, OUT / f"{name}.mid")
        _, pk, _ = C.check(y, False)
        old[name] = {"name": name, "title": TITLES[name], "kind": "sting", "bpm": None, "seconds": round(y.shape[1] / SR, 2),
                     "loop": False, "loop_jump": None, "lufs": round(float(loudness(y)), 1), "peak_db": pk, "desc": desc, **extra}
        print(old[name], flush=True)
    info = [old[n] for n in TITLES if n in old]
    (OUT / "info.json").write_text(json.dumps(info, indent=1))
    (OUT / "index.html").write_text(page(info), encoding="utf-8")
