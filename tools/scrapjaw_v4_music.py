"""Boss Your Friends v4 (HQ brief 2026-11-25, after the user heard v3): Scrapjaw gets THREE different songs, one per
phase, that each start on a beat drop and connect through short transition stings. They come in two style options
so the user can hear a real difference:
- Option A "chip-rock leitmotif" (Undertale-like craft): A1 150 BPM D minor rock, A2 162 BPM E minor skank punk,
  A3 176 BPM F# minor blast "real fight" with the motif augmented on choir + brass.
- Option B "industrial / electronic": B1 140 BPM D minor half-time wobble, B2 150 BPM E minor four-on-the-floor
  EBM, B3 174 BPM F# minor drum'n'bass with a reese bass and the motif huge on supersaws.
One leitmotif runs through all six: the Scrapjaw hook from v3 (D D Eb D, up to C, falling answer;
tools/scrapjaw_music.py), reworked per phase (pushed up an octave, chopped, augmented, sequenced) and moved up a
whole step per phase. Each loop starts on its drop (boom + full band) and ends on a build with a half-beat stop, so
the loop seam and the entry from a transition both land on the drop.
Transitions (one-shots): transA_12, transA_23, transB_12, transB_23. They are bars at the NEXT song's tempo and key.
The game fades the old phase out (~0.3 s) as the transition starts, then starts the next song exactly when the
transition ends (info.json: start_next_at = its length).
Part levels are set by loudness targets (each part rendered, measured, brought to its target in the mix), then the
mix goes to -14 LUFS with a limiter like tools/cozy_music.render.
Usage: python tools/scrapjaw_v4_music.py [--only=A1,B3,transA_12,...]
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt, sosfilt_zi

sys.path.insert(0, str(Path(__file__).resolve().parent))
import boss_your_friends_music as BY  # noqa: E402
import cozy_music as C  # noqa: E402
import scrapjaw_music as SJ  # noqa: E402
from boss_your_friends_music import _place, anvil, at, boom, clank, riser, servo  # noqa: E402
from build_a_pet_audio import finish_shot, level_shot, loudness, ogg_jump  # noqa: E402
from goo_lab_music import hz  # noqa: E402
from scrapjaw_music import fuzz_bass, grinder, jaw, laser  # noqa: E402

from mouthmixer.arrange.render import write_audio  # noqa: E402

SR = C.SR
OUT = BY.OUT
ARGS = {a.split("=")[0]: a.split("=", 1)[1] for a in sys.argv[1:] if "=" in a}
ONLY = ARGS["--only"].split(",") if "--only" in ARGS else None
TARGET = -14.0

# ---- harmony: chords as (degree above the tonic, quality) one per bar; the tonic is D (2) moved by the song's shift
I_, IV, bII, bVI, bVII, V = (0, "m"), (5, "m"), (1, "M"), (8, "M"), (10, "M"), (7, "M")
PROG = {
    "MAIN": [I_, I_, bVI, bVII, I_, I_, bVI, V] * 2,
    "MAIN2": [I_, I_, bVI, bVII, I_, I_, bVI, V],
    "AUG": [I_, I_, bVI, bVII, bVI, bVI, V, V],         # under the augmented hook
    "VAR": [IV, IV, bII, bII, IV, IV, V, V],            # Option A's B section (the v3 B melody)
    "HERO": [bVI, bVII, I_, I_, bVI, bVII, V, V],       # A3's defiant turn
    "C": [I_, bII, I_, bII, bVI, bVII, bVI, V],         # the grind: phrygian Eb against D
    "BREAK": [I_, bVI, bVII, V],
    "BUILD": [bVI, bVI, bVII, bVII, I_, I_, V, V],
}


def chord_pcs(tonic, deg, q):
    r = (tonic + deg) % 12
    return [r, (r + (3 if q == "m" else 4)) % 12, (r + 7) % 12]


def voice(pcs, low):
    return sorted(low + (pc - low) % 12 for pc in pcs)


# ---- the leitmotif (from v3, in D minor) and its reworkings
HOOK, ANS1, ANS2, B_LEAD = SJ.HOOK, SJ.ANS1, SJ.ANS2, SJ.B_LEAD
HEAD = HOOK[:10]                                          # bar 1: D D Eb D F D A G# A C
EBFRAG = [(0, .5, 82), (.5, .5, 79), (1, 1, 75), (2, .5, 79), (2.5, .5, 82), (3, 1, 87)]   # Bb G Eb, over Eb
A_LEAD = SJ.A_LEAD                                        # 8 bars: hook, answer, hook, answer 2
C_LEAD = HEAD + at(EBFRAG, 4) + at(HEAD, 8) + at(EBFRAG, 12) + at(ANS1, 16) + at(ANS2, 24)


def aug(notes, k=2.0):
    return [(b * k, l * k, p) for b, l, p in notes]


AUG_LEAD = aug(HOOK) + at(aug(ANS2), 16)                  # 8 bars, the hook at half speed: "the real fight"


def tr(notes, k):
    return [(b, l, p + k) for b, l, p in notes]


def gate(notes, step=.25, ln=.17):
    """A melody chopped into sixteenth stabs (an industrial gated lead)."""
    return [(b + j * step, ln, p) for b, l, p in notes for j in range(max(1, int(round(l / step))))]


def nv(notes, vel):
    return [(b, l, p, int(min(127, vel))) for b, l, p in notes]


# ---- songs: sections (name, bars, progression key); the tonic shift (0 = D, 2 = E, 4 = F#)
SONGS = {
    "A1": dict(bpm=150, shift=0, title="Option A phase 1: Scrap Chase",
               secs=[("MAIN", 16, "MAIN"), ("VAR", 8, "VAR"), ("C", 8, "C"), ("BREAK", 4, "BREAK"), ("BUILD", 4, "BUILD")],
               note="Drops straight into a rock beat with the hook on a chip lead over fuzz bass; a half-time B "
                    "section, a call-and-response grind section, then a 4-bar breakdown and build back to the drop."),
    "A2": dict(bpm=162, shift=2, title="Option A phase 2: Scrap Brawl",
               secs=[("MAIN", 16, "MAIN"), ("VAR", 8, "VAR"), ("C", 8, "C"), ("BREAK", 4, "BREAK"), ("BUILD", 4, "BUILD")],
               note="A whole step up and faster: a frantic skank-punk beat (kick on every beat, snare on every "
                    "off-beat), chugging guitars and brass stabs, the hook's second pass an octave up, and a "
                    "four-on-the-floor disco-punk B section."),
    "A3": dict(bpm=176, shift=4, title="Option A phase 3: Scrapjaw Unleashed",
               secs=[("AUG", 8, "AUG"), ("MAIN2", 8, "MAIN2"), ("HERO", 8, "HERO"), ("C", 8, "C"), ("MAIN2", 8, "MAIN2"),
                     ("BREAK", 2, "BREAK"), ("BUILD", 2, "BUILD")],
               note="The real fight: the hook at half speed on choir, brass and supersaws over blast-beat double "
                    "kick, then the hook full speed with a harmony, a defiant major-chord section, the grind, the "
                    "hook again and a 4-bar stop-and-build."),
    "B1": dict(bpm=140, shift=0, title="Option B phase 1: Junk Pulse",
               secs=[("MAIN", 16, "MAIN"), ("VAR", 8, "C"), ("BREAK", 8, "BREAK"), ("BUILD", 8, "BUILD")],
               note="A heavy half-time drop: big synth kick, the snare and the hydraulic jaw on beat 3, a wobble "
                    "bass, the hook gated into sixteenth stabs; a double-time B section, a breakdown and a long build."),
    "B2": dict(bpm=150, shift=2, title="Option B phase 2: Assembly Line",
               secs=[("MAIN", 16, "MAIN"), ("VAR", 8, "C"), ("BREAK", 8, "BREAK"), ("BUILD", 8, "BUILD")],
               note="A whole step up into four-on-the-floor industrial (EBM): a rolling sixteenth fuzz bass, "
                    "off-beat open hats, the hook on a supersaw lead with pumping stabs; a half-time wobble drop as "
                    "the B section."),
    "B3": dict(bpm=174, shift=4, title="Option B phase 3: Meltdown",
               secs=[("MAIN", 16, "MAIN"), ("AUG", 8, "AUG"), ("VAR", 8, "C"), ("BREAK", 8, "BREAK"), ("BUILD", 8, "BUILD")],
               note="Drum'n'bass at 174: breakbeats, a reese bass, the hook huge on supersaws with a harmony, then "
                    "the hook at half speed on choir and brass over half-time drums (the real fight), the grind, a "
                    "breakdown and a build."),
}


def bars_of(song):
    """Each bar: (bar, section, bar in section, section length, tonic, chord degree, quality, section start)."""
    out, b = [], 0
    tonic = (2 + song["shift"]) % 12
    for name, n, pk in song["secs"]:
        prog = PROG[pk]
        for i in range(n):
            deg, q = prog[i % len(prog)]
            out.append((b, name, i, n, tonic, deg, q, b - i))
            b += 1
    return out


def low_root(tonic, deg, base=38):  # D2 .. C#3
    return base + ((tonic + deg) % 12 - 2) % 12


def section_melody(song, which):
    """The lead line for the song (beats, in the song's key): which = 'main' | 'double' | 'harmony'."""
    out = []
    style, lv = song["id"][0], int(song["id"][1])
    for name, n, start in sections(song):
        o = start * 4
        if name == "MAIN":
            m = A_LEAD + at(A_LEAD, 32)
            if lv >= 2 and style == "A" and which == "main":
                m = A_LEAD + at(tr(A_LEAD, 12), 32)      # A2: the second pass an octave up
        elif name == "MAIN2":
            m = A_LEAD
        elif name == "AUG":
            m = AUG_LEAD
        elif name == "VAR" and style == "A":
            m = B_LEAD
        elif name in ("VAR", "C"):
            m = C_LEAD
        elif name == "HERO":
            m = hero_lead()
        elif name == "BREAK":
            m = [x for k in range(0, n, 2) for x in at(HEAD, k * 4)]
        else:  # BUILD: the chord climbed in eighths, higher each two bars, a sixteenth run into the drop
            m = []
            for i in range(n):
                deg, q = PROG["BUILD"][8 - n + i]
                ps = voice(chord_pcs(2, deg, q), 62 + 5 * ((8 - n + i) // 2))
                seq = ps + [ps[0] + 12, ps[1] + 12, ps[0] + 12, ps[2], ps[1]]
                last = i == n - 1
                m += [(i * 4 + k * (.25 if last else .5), .2 if last else .45, seq[k % 8] + (12 if last and k >= 8 else 0))
                      for k in range(14 if last else 8)]
        out += [(b + o, l, p + song["shift"]) for b, l, p in m if b < n * 4]
    if which == "harmony":
        out = [(b, l, p + 12) for b, l, p in SJ.harmony(tr(out, -song["shift"]), 0)]
        out = tr(out, song["shift"])
    return out


def hero_lead():
    """A3's defiant section over Bb C Dm Dm Bb C A A: the hook's head answered in long, rising notes."""
    return ([(0, 1, 77), (1, 1, 81), (2, 2, 86), (4, 1, 84), (5, 1, 86), (6, 2, 88), (8, .25, 86), (8.25, .25, 86),
             (8.5, .25, 87), (8.75, .25, 86), (9, .5, 89), (9.5, .5, 86), (10, 2, 93), (12, 4, 89)]
            + [(16, 1, 82), (17, 1, 86), (18, 2, 89), (20, 1, 88), (21, 1, 89), (22, 2, 91), (24, 3, 88), (27, 1, 85),
               (28, 4, 88)])


def sections(song):
    out, b = [], 0
    for name, n, _ in song["secs"]:
        out.append((name, n, b))
        b += n
    return out


# ---- drums
def drums(song):
    """Returns (kit notes, synth-kick notes). Option A plays kit:band; Option B a synth kick under kit:break."""
    style, lv = song["id"][0], int(song["id"][1])
    kit, kick = [], []
    for bar, sec, i, n, *_ in bars_of(song):
        o = bar * 4
        K, S, H, OH, RD, CR = [], [], [], [], [], []
        last_of_sec = i == n - 1
        if sec == "BUILD":
            k = n - i
            dens = 16 if k == 1 else (8 if k <= max(2, n // 4) else 4)
            S = [x * 4 / dens for x in range(dens) if x * 4 / dens < (3.5 if k == 1 else 4)]
            K = [0, 1, 2, 3] if k > 1 else [0, 1, 2, 3]
            K = [x for x in K if x < 3.5]
            kit += [(o + s, .1, 38, int(70 + 50 * (i + s / 4) / n)) for s in S]
            (kick if style == "B" else kit).extend((o + x, .15, 36, int(70 + 45 * (i + x / 4) / n)) for x in K)
            continue
        if sec == "BREAK":
            if lv >= 2 and i >= n // 2:
                kit += [(o + k * .5, .08, 42, 50) for k in range(8)]
            if lv == 3:
                (kick if style == "B" else kit).append((o, .2, 36, 100))
            continue
        if style == "A":
            if sec in ("MAIN", "MAIN2", "AUG"):
                if lv == 1:
                    K, S, H = [0, .75, 2, 2.5], [1, 3], [k * .5 for k in range(8)]
                elif lv == 2:
                    K, S, RD = [0, 1, 2, 3], [.5, 1.5, 2.5, 3.5], [k * .5 for k in range(8)]
                else:
                    K, S, CR = [k * .25 for k in range(16)], [.5, 1, 1.5, 2.5, 3, 3.5], [0]
                    H = [1, 3]
            elif sec == "VAR":
                if lv == 1:
                    K, S, H = [0, .75, 2.5], [2], [k * .5 for k in range(8)]
                else:
                    K, S, OH, H = [0, 1, 2, 3], [1, 3], [.5, 1.5, 2.5, 3.5], [k * .25 for k in range(16)]
            elif sec == "HERO":
                K, S, CR = [0, .5, 1.5, 2, 2.5, 3.5], [1, 3], [0]
                H = [k * .5 for k in range(8)]
            else:  # C
                K = [0, .5, 2, 2.5] if lv == 1 else ([0, .75, 1.5, 2, 2.75, 3.25, 3.5, 3.75] if lv == 2
                                                      else [k * .25 for k in range(16)])
                S, H = [1, 3], [k * .25 for k in range(16)]
        else:
            if sec == "MAIN":
                if lv == 1:
                    K, S, H = [0, .75, 2.75], [2], [k * .5 for k in range(8)] + [3.25, 3.75]
                elif lv == 2:
                    K, S, OH, H = [0, 1, 2, 3], [1, 3], [.5, 1.5, 2.5, 3.5], [k * .25 for k in range(16)]
                else:
                    K = [0, 2.5] if bar % 2 == 0 else [0, 1.75, 2.5]
                    S, H, RD = [1, 3], [k * .5 for k in range(8)], [0, 1, 2, 3]
                    kit += [(o + 1.75, .05, 38, 52), (o + 3.75, .05, 38, 56)]
            elif sec == "AUG":
                K, S, CR, H = [0, 1.5, 2.5], [2], [0], [k * .5 for k in range(8)]
            else:  # VAR (the C progression)
                if lv == 1:
                    K, S, H = [0, 1.5, 2], [1, 3], [k * .25 for k in range(16)]
                elif lv == 2:
                    K, S, H = [0, .75, 2.5], [2], [k * .5 for k in range(8)]
                else:
                    K = [0, 2.5] if bar % 2 == 0 else [0, 1.75, 2.5]
                    S, H = [1, 3], [k * .25 for k in range(16)]
        if last_of_sec:  # a fill: toms on the last two beats (A) or a snare run (B)
            K, S = [x for x in K if x < 2], [x for x in S if x < 2]
            H, OH, RD = [x for x in H if x < 2], [], [x for x in RD if x < 2]
            if style == "A":
                kit += [(o + 2 + k * .25, .15, (38, 50, 50, 48, 48, 45, 45, 43)[k], 100 + 3 * k) for k in range(8)]
            else:
                kit += [(o + 2 + k * .125, .08, 38, 70 + 3 * k) for k in range(15)]
        if i == 0 or (lv == 3 and sec in ("MAIN", "MAIN2", "AUG", "HERO") and style == "A"):
            CR = [0]
        kv = 92 if (style == "A" and lv == 3 and sec != "VAR") else 112
        (kick if style == "B" else kit).extend((o + x, .15, 36, 120 if x in (0, 2) else kv) for x in sorted(set(K)))
        kit += [(o + x, .2, 38, 122 if x in (1, 2, 3) else 104) for x in S]
        kit += [(o + x, .08, 42, 84 if (x * 2) % 2 == 0 else 60) for x in H]
        kit += [(o + x, .3, 46, 86) for x in OH] + [(o + x, .2, 51, 86) for x in RD]
        kit += [(o + x, 1.5, 49 if bar % 2 == 0 else 57, 118) for x in CR]
    return kit, kick


# ---- bass, chords, scrap
def bass(song):
    """(fuzz notes, sub notes, wobble-slow, wobble-fast, reese)."""
    style, lv = song["id"][0], int(song["id"][1])
    fz, sb, ws, wf, rs = [], [], [], [], []
    for bar, sec, i, n, t, deg, q, _ in bars_of(song):
        o, r = bar * 4, low_root(t, deg) - 12
        stop = 3.5 if (sec == "BUILD" and i == n - 1) else 4
        sb.append((o, stop * .97, r, 92))
        if sec == "BREAK":
            continue
        if sec == "BUILD":
            step = .25 if i == n - 1 else .5
            fz += [(o + k * step, step * .8, r, int(70 + 40 * (i + k * step / 4) / n)) for k in range(int(stop / step))]
            continue
        if style == "A" or (style == "B" and sec == "MAIN" and lv == 2):
            if sec == "C" and style == "A":
                fz += [(o + k * .25, .22, r + d, 112 if k % 4 == 0 else 98) for k, d in enumerate(SJ.RIFF) if d is not None]
            elif style == "B":  # EBM rolling bass: the off-beat sixteenths of every beat
                fz += [(o + b + s, .2, r + (12 if (b == 3 and s == .75) else 0), 108 if s == .25 else 96)
                       for b in range(4) for s in (.25, .5, .75)]
            elif sec == "VAR" and lv >= 2:  # disco octaves
                fz += [(o + k * .5, .4, r + (12 if k % 2 else 0), 108) for k in range(8)]
            elif sec == "VAR":
                fz += [(o, 2.4, r, 110), (o + 2.5, .4, r, 100), (o + 3, .4, r + 12, 100), (o + 3.5, .4, r + 7, 100)]
            elif lv == 3:
                fz += [(o + k * .25, .22, r + (12 if k % 8 == 6 else 0), 112 if k % 4 == 0 else 96) for k in range(16)]
            else:
                fz += [(o + k * .5, .42, r + (0, 0, 12, 0, 0, 0, 12, 7)[k], 110 if k % 2 == 0 else 98) for k in range(8)]
        elif sec == "MAIN" and lv == 1 or sec == "VAR" and lv == 2:  # wobble drops
            ws += [(o, 2, r, 116)]
            wf += [(o + 2, 1.5, r, 116), (o + 3.5, .5, r + 12, 110)]
        elif sec == "VAR" and lv == 1:
            fz += [(o + k * .5, .42, r + (0, 12)[k % 2], 108) for k in range(8)]
        else:  # B3: reese; B3's VAR: wobble stabs on the eighths
            if sec == "VAR":
                wf += [(o + k * .5, .4, r, 112) for k in range(8) if k not in (3, 7)]
            else:
                rs += [(o, 3.9, r, 116)]
    return fz, sb, ws, wf, rs


def chordparts(song):
    """(guitar power chords, brass stabs, choir, supersaw, pluck arps)."""
    style, lv = song["id"][0], int(song["id"][1])
    gt, br, ch, ss, ar = [], [], [], [], []
    for bar, sec, i, n, t, deg, q, _ in bars_of(song):
        o = bar * 4
        pcs = chord_pcs(t, deg, q)
        r = low_root(t, deg)
        pw = (r, r + 7, r + 12)
        v4 = voice(pcs, 60)
        v4 = v4 + [v4[0] + 12]
        if sec not in ("BREAK", "BUILD"):
            ps = voice(pcs, 64)
            seq = ps + [ps[0] + 12, ps[1] + 12, ps[0] + 12] + ps[::-1][:-1]
            ar += [(o + k * .25, .18, seq[k % len(seq)], 70 if k % 2 == 0 else 56) for k in range(16)]
        else:
            ar += [(o + k * .5, .4, voice(pcs, 64)[k % 3] + 12 * (k % 2), 54) for k in range(8)]
        if style == "A":
            if sec == "C":
                gt += [(o + k * .25, .22, p + d, 112 if k % 4 == 0 else 98) for k, d in enumerate(SJ.RIFF) if d is not None
                       for p in pw]
            elif sec in ("BREAK", "BUILD"):
                pass
            elif lv == 1:
                gt += [(o, .9, p, 112) for p in pw] + [(o + 2.5, .4, p, 104) for p in pw]
            elif sec == "HERO" or (sec == "AUG"):
                gt += [(o, 3.8, p, 116) for p in pw]
            elif lv == 2:
                ks = [k * .5 for k in range(6)] + [3, 3.25, 3.5]
                gt += [(o + k, .3, p, 110 if k in (0, 2) else 98) for k in ks for p in pw]
            else:
                gt += [(o + k * .25, .2, p, 112 if k % 4 == 0 else 96) for k in range(16) for p in pw]
            if lv >= 2 and sec in ("MAIN", "MAIN2", "C"):
                br += [(o + k, .3, p, 110) for k in (.5, 2.5, 3.5) for p in v4]
            if lv == 3 and sec in ("AUG", "HERO", "MAIN2"):
                ch += [(o, 3.95, p, 104) for p in voice(pcs, 55) + [voice(pcs, 55)[0] + 12]]
                br += [(o, 1.9, p, 112) for p in v4] if sec != "MAIN2" else []
            if lv == 3 and sec == "AUG":
                ss += [(o, 3.95, p, 100) for p in voice(pcs, 57) + [voice(pcs, 57)[0] + 12]]
        else:
            vs = voice(pcs, 60) + [voice(pcs, 60)[0] + 12]
            if sec == "BREAK":
                ss += [(o, 3.95, p, 70) for p in vs]
            elif sec == "BUILD":
                ss += [(o + k * .5, .3, p, int(40 + 60 * (i * 8 + k) / (n * 8))) for k in range(8 if i < n - 1 else 7)
                       for p in vs]
            elif lv == 1:
                ss += [(o + x, .35, p, 108) for x in (0, 1.5, 3) for p in vs]
            elif lv == 2 and sec == "MAIN":
                ss += [(o + k + .5, .3, p, 104) for k in range(4) for p in vs]
            elif lv == 3 and sec == "AUG":
                ch += [(o, 3.95, p, 108) for p in voice(pcs, 55) + [voice(pcs, 55)[0] + 12]]
                br += [(o, 1.9, p, 112) for p in v4] + [(o + 2.5, .4, p, 112) for p in v4]
                gt += [(o, 3.8, p, 116) for p in pw]
            elif lv == 3:
                ss += [(o, 1.9, p, 100) for p in vs] + [(o + 2.5, .4, p, 108) for p in vs] + [(o + 3.5, .4, p, 108) for p in vs]
            else:  # B2's VAR: power chords under the wobble
                gt += [(o, .9, p, 112) for p in pw] + [(o + 2.5, .4, p, 108) for p in pw]
            if lv == 3 and sec == "MAIN":
                gt += [(o + k * .5, .3, p, 104) for k in range(8) for p in pw]
    return gt, br, ch, ss, ar


def scrap(song):
    """(anvil, clank, jaw, grinder, servo, laser, riser, boom)."""
    style, lv = song["id"][0], int(song["id"][1])
    a, c, j, g, s, lz, rz, bm = [], [], [], [], [], [], [], []
    for bar, sec, i, n, t, deg, q, _ in bars_of(song):
        o = bar * 4
        r = low_root(t, deg)
        if bar == 0:
            bm.append((0, 3, r, 127))
        if sec in ("BREAK",):
            if i == 0:
                j.append((o, .5, 74, 110))
            continue
        if sec == "BUILD":
            if i == 0:
                rz.append((o, n * 4 - .5, 50, 110))
                s.append((o + (n * 4 - 2.5), 2, 50, 100))
            continue
        a += [(o + 1.5, .1, 86, 86), (o + 3.5, .1, 89, 82)] + ([(o + 3.75, .1, 93, 72)] if lv == 3 else [])
        if bar % 2 == 0:
            c.append((o, .2, 62, 100))
        if style == "B" and (sec == "MAIN" and lv == 1 or sec == "VAR" and lv == 2 or sec == "AUG"):
            j.append((o + 2, .35, 74, 116))
        elif bar % 2 == 1:
            j.append((o + 3, .5, 74, 100))
        if sec == "C" or (style == "B" and sec == "VAR"):
            g += [(o + k * .25, .25, r + 25, 92) for k, d in enumerate(SJ.RIFF) if d == 1]
        if style == "B" and sec == "MAIN" and lv == 1:
            g += [(o + 3.5, .25, r + 24, 96), (o + 3.75, .25, r + 25, 100)]
        if (lv == 3 or style == "B") and bar % 4 == 2:
            lz.append((o + 2, 1.2, 96, 96))
        if i == n - 1:
            s.append((o + 2, 2, 50, 92))
    return a, c, j, g, s, lz, rz, bm


# ---- new sounds: f(notes [(start s, length s, pitch, vel)], total s) -> (2, n)
def _lp(x, hi, order=2):
    return sosfilt(butter(order, min(hi, SR / 2 - 200), "lowpass", fs=SR, output="sos"), x)


def kick(ns, total):
    """A big synth kick: a sine falling 220 -> 46 Hz, a click on the attack, driven a little."""
    out = np.zeros((2, int(total * SR)), np.float32)
    n = int(.45 * SR)
    tt = np.arange(n) / SR
    f = 46 + 174 * np.exp(-tt / .03)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / .28)
    click = np.random.default_rng(5).standard_normal(n) * np.exp(-tt / .002) * .5
    x = np.tanh(2.2 * (body + click))
    for t, l, p, v in ns:
        _place(out, x, t, v)
    return out


DET = (-.28, -.17, -.07, 0, .07, .17, .28)  # semitones


def supersaw(ns, total):
    """Seven detuned saws spread across the stereo field, rolled off above 7 kHz."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(13)
    for t, l, p, v in ns:
        n = int((l + .08) * SR)
        tt = np.arange(n) / SR
        env = np.minimum(1, tt / .006) * np.clip((l + .08 - tt) / .08, 0, 1)
        L, R = np.zeros(n), np.zeros(n)
        for k, d in enumerate(DET):
            x = 2 * ((hz(p + d) * tt + rng.random()) % 1) - 1
            w = k / (len(DET) - 1)
            L += x * (1 - w * .8)
            R += x * (.2 + w * .8)
        y = np.stack([_lp(L, 7000), _lp(R, 7000)]) * env / len(DET)
        i = int(t * SR)
        m = min(n, out.shape[1] - i)
        if m > 0:
            out[:, i:i + m] += y[:, :m] * (v / 127)
    return out


def _wobble(rate):
    """A wobble bass: saw + square through a low-pass swept by an LFO at `rate` cycles per second, driven."""
    def wob(ns, total):
        out = np.zeros((2, int(total * SR)), np.float32)
        blk = 128
        for t, l, p, v in ns:
            n = int((l + .02) * SR)
            tt = np.arange(n) / SR
            ph = (hz(p) * tt) % 1
            x = (2 * ph - 1) + .6 * np.sign(np.sin(2 * np.pi * ph)) + .9 * np.sin(np.pi * hz(p) * tt)
            y = np.zeros(n)
            zi = None
            for k in range(0, n, blk):
                lfo = .5 - .5 * np.cos(2 * np.pi * rate * tt[k])
                sos = butter(2, 120 + 2600 * lfo ** 1.5, "lowpass", fs=SR, output="sos")
                if zi is None:
                    zi = sosfilt_zi(sos) * x[0]
                y[k:k + blk], zi = sosfilt(sos, x[k:k + blk], zi=zi)
            env = np.minimum(1, tt / .004) * np.clip((l + .02 - tt) / .02, 0, 1)
            _place(out, np.tanh(2.5 * y) * env, t, v)
        return out
    return wob


def reese(ns, total):
    """A reese bass: two saws a few cents apart plus a sine an octave down, low-passed at 800 Hz and driven."""
    out = np.zeros((2, int(total * SR)), np.float32)
    for t, l, p, v in ns:
        n = int((l + .03) * SR)
        tt = np.arange(n) / SR
        x = sum(2 * ((hz(p + d) * tt + o) % 1) - 1 for d, o in ((-.12, 0), (.12, .37))) + 1.2 * np.sin(np.pi * hz(p) * tt)
        env = np.minimum(1, tt / .01) * np.clip((l + .03 - tt) / .03, 0, 1)
        y = np.tanh(1.8 * _lp(x, 800)) * env
        i = int(t * SR)
        m = min(n, out.shape[1] - i)
        if m > 0:  # a slow stereo phase: the two saws favour opposite sides
            w = .5 + .3 * np.sin(2 * np.pi * .7 * tt[:m])
            out[0, i:i + m] += y[:m] * w * (v / 127)
            out[1, i:i + m] += y[:m] * (1 - w) * (v / 127)
    return out


# ---- the parts of a song: (instrument, notes, loudness target in LUFS for that part on its own)
def parts_for(sid):
    song = dict(SONGS[sid], id=sid)
    style, lv, bpm = sid[0], int(sid[1]), song["bpm"]
    lead = section_melody(song, "main")
    kit, kk = drums(song)
    fz, sb, ws, wf, rs = bass(song)
    gt, br, ch, ss, ar = chordparts(song)
    a, c, j, g, s, lz, rz, bm = scrap(song)
    wob_slow, wob_fast = _wobble(bpm / 60), _wobble(bpm / 60 * 2)
    wob_slow.__name__, wob_fast.__name__ = "wobble_slow", "wobble_fast"
    P = []
    if style == "A":
        P += [("synth:chip_pulse", nv(lead, 108), -22),
              ("kit:band", kit, -20.5)]
        if lv >= 2:
            P += [("synth:saw_lead", nv(tr(section_melody(song, "double"), -12), 94), -28)]
        if lv == 3:
            P += [("synth:chip_square", nv(section_melody(song, "harmony"), 90), -30),
                  ("gm:overdrive_guitar", nv([x for x in lead if bars_of(song)[int(x[0] // 4)][1] == "HERO"], 104), -27)]
    else:
        lead_b = []
        for x in lead:
            sec = bars_of(song)[min(int(x[0] // 4), len(bars_of(song)) - 1)][1]
            lead_b.append((sec, x))
        if lv == 1:
            gl = gate([x for sec, x in lead_b if sec == "MAIN"])
            P += [("synth:saw_lead", nv(gl, 104), -23),
                  ("synth:chip_pulse", nv([x for sec, x in lead_b if sec != "MAIN"], 104), -23)]
        else:
            main = [x for sec, x in lead_b if sec in ("MAIN", "BUILD")]
            P += [(supersaw, nv(main, 112), -23),
                  ("synth:chip_pulse", nv(tr(main, 12), 90), -31)]
            if lv == 2:
                P += [("synth:saw_lead", nv(gate([x for sec, x in lead_b if sec in ("VAR",)]), 104), -23),
                      ("synth:chip_pulse", nv([x for sec, x in lead_b if sec == "BREAK"], 100), -25)]
            else:
                P += [("gm:brass_section", nv([x for sec, x in lead_b if sec == "AUG"], 112), -24),
                      ("synth:chip_pulse", nv([x for sec, x in lead_b if sec in ("VAR", "BREAK")], 106), -23),
                      ("synth:chip_square", nv([x for x in section_melody(song, "harmony")
                                                if bars_of(song)[int(x[0] // 4)][1] == "MAIN"], 90), -30)]
        P += [("kit:break", kit, -22), (kick, kk, -21)]
    if fz:
        P.append((fuzz_bass, fz, -24))
    P.append(("synth:sub_bass", sb, -29))
    if ws:
        P.append((wob_slow, ws, -23))
    if wf:
        P.append((wob_fast, wf, -23.5))
    if rs:
        P.append((reese, rs, -23))
    if gt:
        P.append(("gm:distortion_guitar", gt, -24 if style == "A" else -27))
    if br:
        P.append(("gm:brass_section", br, -27))
    if ch:
        P.append(("gm:choir", ch, -28))
    if ss:
        P.append((supersaw, ss, -26 if style == "B" else -30))
    P.append(("synth:pluck", ar, -31 if style == "A" else -32))
    P += [(anvil, a, -31), (clank, c, -31), (jaw, j, -29), (servo, s, -34), (boom, bm, -21)]
    if g:
        P.append((grinder, g, -33))
    if lz:
        P.append((laser, lz, -31))
    if rz:
        P.append((riser, rz, -30))
    if lv < 3 or style == "B":
        P.append(("gm:orchestra_hit", [(0, .5, 62 + song["shift"], 120)], -25))
    if lv == 3 and style == "A":
        P.append(("gm:orchestra_hit", [(st * 4, .5, 62 + song["shift"], 118) for nm, _, st in sections(song)
                                       if nm not in ("BREAK", "BUILD")], -27))
        P.append(("gm:timpani", [(b * 4 + k, .5, low_root(*bb[4:6]), 116) for bb in bars_of(song)
                                 for b in [bb[0]] for k in (0, 2) if bb[1] in ("AUG", "HERO")], -28))
    return [p for p in P if p[1]], song


# ---- rendering with loudness-targeted parts
def one_part(inst, notes, bpm, beats, loop, rng):
    spb = 60 / bpm
    total = beats * spb * (3 if loop else 1) + 3.0
    ns = [(b * spb, max(0.05, l * spb), p, v) for b, l, p, v in notes]
    if loop:
        ns += [(t + k * beats * spb, l, p, v) for k in (1, 2) for t, l, p, v in ns]
    if callable(inst):
        y = np.asarray(inst(ns, total), np.float32)
    elif inst.startswith("gm:"):
        bn = [(b + k * beats, l, p, v) for k in ((0, 1, 2) if loop else (0,)) for b, l, p, v in notes]
        y = C.R.render_track(C.Track(inst, "lead", inst[3:], bn), bpm, total, rng)
    else:
        y = np.asarray(C.I.render(C.K.register(inst), ns, total, rng), np.float32)
        y = np.stack([y, y]) if y.ndim == 1 else y
    out = np.zeros((2, int(total * SR)), np.float32)
    m = min(out.shape[1], y.shape[1])
    out[:, :m] = y[:, :m]
    return out


def render(parts, bpm, beats, loop, target_lufs=TARGET):
    from pedalboard import Limiter

    rng = np.random.default_rng(1)
    a = int(round(beats * 60 / bpm * SR))
    mix = None
    for inst, notes, target in parts:
        y = one_part(inst, notes, bpm, beats, loop, rng)
        seg = y[:, a:2 * a] if loop else y
        lv = loudness(seg)
        if not np.isfinite(lv):
            continue
        y *= np.float32(10 ** ((target - lv) / 20))
        mix = y if mix is None else mix + y
    part = (lambda x: x[:, a:2 * a]) if loop else (lambda x: x)
    raw, g = mix, 10 ** ((target_lufs - loudness(part(mix))) / 20)
    for _ in range(6):
        mix = Limiter(threshold_db=-3, release_ms=80)(raw * np.float32(g), SR) * np.float32(10 ** (-1 / 20))
        g *= 10 ** ((target_lufs - loudness(part(mix))) / 20)
    mix = np.clip(mix, -10 ** (-1 / 20), 10 ** (-1 / 20))
    if not loop:
        return mix
    keep = part(mix).copy()
    f = int(0.02 * SR)
    r = np.linspace(0, 1, f, dtype=np.float32)
    keep[:, :f] = keep[:, :f] * r + mix[:, 2 * a:2 * a + f] * (1 - r)
    return keep


# ---- transitions, in seconds (rendered at 60 BPM, so one beat = one second). The game waits for the next bar line
# of the playing song (a bar is 240 / bpm s, counted from the loop start), stops it there and starts the transition;
# when the transition ends (start_next_at) the next song starts at 0, on its drop. Bar 1 is in the OLD song's tempo
# and key: a fill with the hook's head that pivots from the old V chord to the new key's V. Then the build in the NEW
# tempo and key.
def transition(frm, to):
    s0, s1 = SONGS[frm], SONGS[to]
    style, lv = to[0], int(to[1])
    p0, p1 = 60 / s0["bpm"], 60 / s1["bpm"]
    t0, t1 = (2 + s0["shift"]) % 12, (2 + s1["shift"]) % 12
    v0, v1 = low_root(t0, 7), low_root(t1, 7)

    def T(b, l, p, v, sp=p0, off=0.0):
        return (off + b * sp, l * sp, p, int(min(127, v)))

    def pw(r):
        return (r, r + 7, r + 12)

    kitn = "kit:band" if style == "A" else "kit:break"
    head0, head1 = tr(HEAD[:7], s0["shift"]), tr(HEAD[:7], s1["shift"])
    B1 = 4 * p0  # where the new tempo starts
    kit = ([T(0, 1.5, 49, 118), T(0, .2, 36, 120), T(1, .2, 38, 118)]
           + [T(2 + k * .25, .2, (38, 50, 50, 48, 48, 45, 45, 43)[k], 100 + 3 * k) for k in range(8)])
    kk = [T(0, .2, 36, 120), T(1.5, .2, 36, 110)] if style == "B" else []
    gtr = [T(0, 1.4, p, 116) for p in pw(v0)] + [T(2, 2, p, 112) for p in pw(v1)]
    fz = [T(k * .5, .4, (v0 if k < 4 else v1) - 12, 106) for k in range(8)]
    brass = ([T(0, .5, p, 112) for p in voice(chord_pcs(t0, 7, "M"), 60)]
             + [T(2, 1.8, p, 104) for p in voice(chord_pcs(t1, 7, "M"), 60)])
    lead = [T(b, l, p, 108) for b, l, p in (head0 if style == "A" else gate(head0))]
    if lv == 2:  # then one bar in the new tempo: snare roll, riser, the head in the new key, a half-beat stop
        n_new = 4
        lead += [T(b, l, p, 110, p1, B1) for b, l, p in (head1 if style == "A" else gate(head1))]
        kit += [T(k * .25, .1, 38, 70 + 4 * k, p1, B1) for k in range(14)] + [T(0, .2, 36, 116, p1, B1)]
        fz += [T(k * .5, .4, v1 - 12, 104 + 2 * k, p1, B1) for k in range(7)]
        gtr += [T(k * .5, .3, p, 100 + 3 * k, p1, B1) for k in range(7) for p in pw(v1)]
        extra = [(riser, [(B1 - 2 * p0, 2 * p0 + 3.5 * p1, 50, 112)], -26),
                 (servo, [(B1, 3 * p1, v1, 100)], -31), (jaw, [(B1 - .5 * p0, .5, 74, 112)], -28)]
    else:  # two bars, "the real fight": a jaw slam + boom on the new tempo's downbeat, the head slowly on brass +
        # choir, a laser, then a snare roll and riser into the drop
        n_new = 8
        slow = [(b * 2 + .5, l * 2, p) for b, l, p in tr(HEAD[:6], s1["shift"])]
        brass += [T(b, l, p, 114, p1, B1) for b, l, p in slow]
        kit += [T(0, 1.5, 49, 122, p1, B1), T(0, .2, 36, 124, p1, B1)]
        kit += [T(4 + k * .125, .08, 38, 60 + 2 * k, p1, B1) for k in range(28)]
        fz += [T(4 + k * .5, .4, v1 - 12, 100 + 3 * k, p1, B1) for k in range(7)]
        extra = [(jaw, [(B1, .6, 74, 127)], -22), (boom, [(B1, 3, v1, 127)], -21),
                 ("gm:choir", [T(.5, 6.5, p, 100, p1, B1) for p in voice(chord_pcs(t1, 0, "m"), 55)], -27),
                 (laser, [(B1 + .2, 1.5, 100, 110)], -27), (riser, [(B1 + 3 * p1, 4.5 * p1, 50, 116)], -25),
                 ("synth:sub_bass", [(B1, 7.5 * p1, low_root(t1, 0), 90)], -28)]
    parts = [("synth:chip_pulse" if style == "A" else "synth:saw_lead", lead, -21), (kitn, kit, -20),
             ("gm:distortion_guitar", gtr, -25), (fuzz_bass, fz, -25), ("gm:brass_section", brass, -24),
             (anvil, [T(1.5, .1, 86, 86), T(3.5, .1, 89, 82)], -31)] + extra
    if kk:
        parts.append((kick, kk, -22))
    return round(B1 + n_new * p1, 3), parts


def intro():
    """The pre-fight loop (150 BPM, D minor, 8 bars, quiet): a sub drone, a soft choir, a heartbeat kick, clock-tick
    anvils, filtered arps, the hook's head on a soft chip, a servo and a jaw twitch: the mech is waiting."""
    prog = [I_, I_, bVI, bVI, I_, I_, bVII, V]
    sub, ch, ar, kit = [], [], [], []
    for i, (deg, q) in enumerate(prog):
        o, pcs = i * 4, chord_pcs(2, deg, q)
        sub.append((o, 3.95, low_root(2, deg) - 12, 80))
        ch += [(o, 3.95, p, 60) for p in voice(pcs, 57)]
        ar += [(o + k * .5, .4, voice(pcs, 62)[k % 3] + 12 * (k % 4 == 3), 46) for k in range(8)]
        kit += [(o, .2, 36, 74), (o + .5, .2, 36, 54), (o + 2, .2, 36, 70), (o + 2.5, .2, 36, 50)]
    parts = [("synth:sub_bass", sub, -26), ("gm:choir", ch, -30), ("synth:pluck", ar, -31), ("kit:band", kit, -27),
             (anvil, [(k * .5, .05, 98, 40 + 12 * (k % 2 == 0)) for k in range(64)], -36),
             ("synth:chip_pulse", nv(at(HEAD, 8) + at(HEAD, 24), 70), -27),
             (servo, [(12, 2, 40, 80), (28, 2, 45, 86)], -33), (jaw, [(31, .4, 74, 90)], -31),
             (clank, [(0, .2, 60, 80), (20, .2, 62, 80)], -32)]
    return 150, 32, parts


def wake():
    """Scrapjaw Wake v4 (4.0 s, in seconds): built on a 150 BPM grid that lands on the roar at 3.35 s, where
    phase 1 starts (its bar-1 drop is the impact). Clanks and servos power up, jaw hisses, the hook's head low on
    brass, anvils speeding up, a snare roll and riser stopping just before the roar; on the roar a jaw slam, a crash
    and the eye laser (no boom: the song's drop brings it)."""
    H, sp = 3.35, .4
    acc, t, gap = [], .1, .3
    while t < H - .08:
        acc.append(t)
        t += gap
        gap = max(.05, gap * .82)

    def g(beats_before):
        return H - beats_before * sp

    head = [(g(6) + b * sp, l * sp, p - 12, 110) for b, l, p in HEAD[:7]]
    parts = [("synth:sub_bass", [(0, H, 26, 80)], -25),
             (clank, [(0, .2, 62, 120), (g(7), .2, 60, 100)], -27),
             (servo, [(.15, 1.2, 38, 90), (1.5, 1.6, 45, 110)], -30),
             (jaw, [(.8, .4, 74, 100), (g(2), .35, 74, 110), (H, .6, 74, 127)], -24),
             ("gm:brass_section", head, -24), ("sfz:trombone", [(a, b, c - 12, d) for a, b, c, d in head], -27),
             (anvil, [(x, .1, 86 + k % 5, 70 + min(50, 4 * k)) for k, x in enumerate(acc)], -30),
             (fuzz_bass, [(g(4) + k * sp / 2, sp * .4, 33, 90 + 4 * k) for k in range(8)], -26),
             ("kit:band", [(g(4) + k * sp / 4, .05, 38, 54 + 4 * k) for k in range(15)]
              + [(H, .2, 36, 127), (H, 1, 49, 127), (H, 1, 52, 118)], -20),
             (riser, [(1.0, H - 1.05, 50, 112)], -26),
             (laser, [(H + .02, .6, 100, 112)], -26)]
    return 4.0, parts, H


# ---- page
def page(info):
    import html as H

    rows = ""
    groups = (("0", "Before the fight (both options)"), ("A", "Option A (main): chip-rock leitmotif"),
              ("B", "Option B (alternative): industrial / electronic"))
    for grp, title in groups:
        rows += f"<h2>{title}</h2><table>"
        for i in info:
            if i.get("option") != grp:
                continue
            extra = (f' &middot; next one starts at {i["start_next_at"]} s' if i.get("start_next_at") else "")
            rows += (f'<tr><td><b>{H.escape(i["title"])}</b> <span class="m">({H.escape(i["name"])})</span><br>'
                     f'<span class="m">{H.escape(i["desc"])}</span></td><td>{i["seconds"]} s'
                     f'{", " + str(i["bpm"]) + " BPM" if i.get("bpm") else ""}{", loop" if i["loop"] else ""}{extra}'
                     f'<br><span class="m">{i["lufs"]} LUFS, peak {i["peak_db"]} dBFS</span></td>'
                     f'<td><audio controls{" loop" if i["loop"] else ""} preload="none" src="{H.escape(i["name"])}.ogg">'
                     f'</audio></td></tr>')
        rows += "</table>"
    meta = json.dumps({i["name"]: {"bar": 240 / i["bpm"] if i.get("bpm") else None, "next": i.get("start_next_at")}
                       for i in info})
    js = ("<script>const M=" + meta + ";let ctx=null,srcs=[];const B={};"
          "async function L(n){if(!B[n]){const r=await fetch(n+'.ogg');B[n]=await ctx.decodeAudioData(await r.arrayBuffer())}return B[n]}"
          "function stopAll(){srcs.forEach(s=>{try{s.stop()}catch(e){}});srcs=[]}"
          "function P(n,t,loop,stopAt,fade){const s=ctx.createBufferSource(),g=ctx.createGain();s.buffer=B[n];s.loop=loop;"
          "s.connect(g).connect(ctx.destination);s.start(t);if(stopAt){if(fade){g.gain.setValueAtTime(1,stopAt-fade);"
          "g.gain.linearRampToValueAtTime(0,stopAt)}s.stop(stopAt)}srcs.push(s)}"
          "async function fight(o,secs){stopAll();ctx=ctx||new AudioContext();await ctx.resume();"
          "const N=['fight_v4_intro','wake_v4','fight_v4_'+o+'1','trans'+o+'_12','fight_v4_'+o+'2','trans'+o+'_23','fight_v4_'+o+'3'];"
          "await Promise.all(N.map(L));let t=ctx.currentTime+.15;P(N[0],t,true,t+8,.3);t+=8;P(N[1],t,false);t+=M[N[1]].next;"
          "for(const k of [2,4]){const bar=M[N[k]].bar,d=Math.ceil(secs/bar)*bar;P(N[k],t,true,t+d,.01);t+=d;"
          "P(N[k+1],t,false);t+=M[N[k+1]].next}P(N[6],t,true)}</script>")
    return ('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Scrapjaw v4 boss music</title>\n<style>:root{--bg:#f3f1ee;--fg:#1d1b19;--line:#d8d2ca;--m:#6f675e}'
            '@media (prefers-color-scheme:dark){:root{--bg:#171513;--fg:#ece6df;--line:#3a352f;--m:#a39a90}}'
            'body{font:15px/1.5 system-ui;background:var(--bg);color:var(--fg);max-width:980px;margin:24px auto;'
            'padding:0 16px}table{border-collapse:collapse;width:100%;margin-bottom:12px}td{border:1px solid var(--line);'
            'padding:8px;vertical-align:top}.m{color:var(--m);font-size:.9em}audio{width:260px;max-width:100%}'
            'button{font:inherit;padding:6px 12px;margin:4px 8px 4px 0}</style>\n'
            '<h1>Scrapjaw boss music v4</h1><p class="m">Option A is the main pick; B is the alternative. Each phase '
            'is its own song that starts on a beat drop. "Play the whole fight" plays it the way the game will: '
            '8 s of the quiet lead-in, the Wake sting (phase 1 starts on the roar), then each phase for about '
            '30 s, switching on the next bar line into the transition, which hands over on the next drop.</p>'
            '<button onclick="fight(\'A\',30)">Play the whole fight: Option A</button>'
            '<button onclick="fight(\'B\',30)">Play the whole fight: Option B</button>'
            '<button onclick="stopAll()">Stop</button>' + rows + js + '\n')


if __name__ == "__main__":
    path = OUT / "info.json"
    info = json.loads(path.read_text()) if path.exists() else []
    new = []
    for sid in SONGS:
        name = f"fight_v4_{sid}"
        if ONLY and sid not in ONLY:
            continue
        parts, song = parts_for(sid)
        beats = sum(n for _, n, _ in song["secs"]) * 4
        y = render(parts, song["bpm"], beats, True)
        write_audio(y, OUT / f".{name}.tmp.ogg")
        (OUT / f".{name}.tmp.ogg").replace(OUT / f"{name}.ogg")
        C.midi(parts, song["bpm"], 4, OUT / f"{name}.mid")
        _, pk, jump = C.check(y, True)
        new.append({"name": name, "title": song["title"], "option": sid[0], "phase": int(sid[1]), "kind": "music",
                    "bpm": song["bpm"], "key": ["D", "E", "F#"][song["shift"] // 2] + " minor",
                    "seconds": round(y.shape[1] / SR, 3), "samples": int(y.shape[1]), "loop": True, "loop_jump": jump,
                    "loop_jump_ogg": ogg_jump(OUT / f"{name}.ogg"), "lufs": round(float(loudness(y)), 1),
                    "peak_db": pk, "desc": song["note"],
                    "sections": [[s, n] for s, n, _ in song["secs"]]})
        print({k: v for k, v in new[-1].items() if k != "desc"}, flush=True)
    for o in "AB":
        for a, b in ((1, 2), (2, 3)):
            name = f"trans{o}_{a}{b}"
            if ONLY and name not in ONLY:
                continue
            frm, to = f"{o}{a}", f"{o}{b}"
            secs, parts = transition(frm, to)
            y = render(parts, 60, secs, False)
            y = finish_shot(y, secs, -1.0, mono=False, fade=0.02)
            y = level_shot(y, -16.5)
            write_audio(y, OUT / f".{name}.tmp.ogg")
            (OUT / f".{name}.tmp.ogg").replace(OUT / f"{name}.ogg")
            C.midi(parts, 60, 4, OUT / f"{name}.mid")
            _, pk, _ = C.check(y, False)
            b0, b1 = SONGS[frm]["bpm"], SONGS[to]["bpm"]
            desc = (f"Phase {a} to {b}: one bar at {b0} BPM (a tom fill and the hook's head, pivoting to the new "
                    f"key's V), then " + (f"one bar at {b1} BPM: the head in the new key over a snare roll and "
                    f"riser, a half-beat stop, then the drop." if b == 2 else f"two bars at {b1} BPM, the real "
                    f"fight: a jaw slam and boom, the head slowly on brass and choir, a laser, a snare roll and "
                    f"riser into the drop."))
            new.append({"name": name, "title": f"Option {o}: transition {a} to {b}", "option": o, "kind": "sting",
                        "bpm": None, "seconds": secs, "loop": False, "loop_jump": None,
                        "lufs": round(float(loudness(y)), 1), "peak_db": pk, "start_next_at": secs,
                        "start_on_bar_line_of": f"fight_v4_{frm}", "bar_seconds": round(240 / b0, 4), "desc": desc})
            print({k: v for k, v in new[-1].items() if k != "desc"}, flush=True)
    if not ONLY or "intro" in ONLY:
        name = "fight_v4_intro"
        bpm, beats, parts = intro()
        y = render(parts, bpm, beats, True, -20.0)
        write_audio(y, OUT / f".{name}.tmp.ogg")
        (OUT / f".{name}.tmp.ogg").replace(OUT / f"{name}.ogg")
        C.midi(parts, bpm, 4, OUT / f"{name}.mid")
        _, pk, jump = C.check(y, True)
        new.append({"name": name, "title": "Pre-fight lead-in (both options)", "option": "0", "phase": 0,
                    "kind": "music", "bpm": bpm, "key": "D minor", "seconds": round(y.shape[1] / SR, 3),
                    "samples": int(y.shape[1]), "loop": True, "loop_jump": jump,
                    "loop_jump_ogg": ogg_jump(OUT / f"{name}.ogg"), "lufs": round(float(loudness(y)), 1),
                    "peak_db": pk, "desc": "Loops quietly (-20 LUFS) until the fight starts: sub drone, soft choir, "
                    "a heartbeat kick, clock-tick anvils, filtered arps and the hook's head on a soft chip."})
        print({k: v for k, v in new[-1].items() if k != "desc"}, flush=True)
    if not ONLY or "wake" in ONLY:
        name = "wake_v4"
        secs, parts, hit = wake()
        y = render(parts, 60, secs, False)
        y = finish_shot(y, secs, -1.0, mono=False, fade=0.1)
        y = level_shot(y, -18.0)
        write_audio(y, OUT / f".{name}.tmp.ogg")
        (OUT / f".{name}.tmp.ogg").replace(OUT / f"{name}.ogg")
        C.midi(parts, 60, 4, OUT / f"{name}.mid")
        _, pk, _ = C.check(y, False)
        new.append({"name": name, "title": "Scrapjaw Wake v4 (both options)", "option": "0", "phase": 0.5,
                    "kind": "sting", "bpm": None, "seconds": secs, "loop": False, "loop_jump": None,
                    "lufs": round(float(loudness(y)), 1), "peak_db": pk, "hit_at": hit, "start_next_at": hit,
                    "desc": "Plays when the pilot grab starts (fade the lead-in out over 0.3 s). Powers up into the "
                    "roar at 3.35 s; start phase 1 at 0 exactly on the roar, so its drop is the impact."})
        print({k: v for k, v in new[-1].items() if k != "desc"}, flush=True)
    byname = {i["name"]: i for i in new}
    info = [byname.pop(i["name"], i) for i in info] + list(byname.values())
    path.write_text(json.dumps(info, indent=1))
    v4 = sorted([i for i in info if i["name"].startswith(("fight_v4_", "transA", "transB", "wake_v4"))],
                key=lambda i: (i["option"], i["phase"] if "phase" in i else (1.5 if i["name"].endswith("12") else 2.5)))
    (OUT / "v4.html").write_text(page(v4), encoding="utf-8")
