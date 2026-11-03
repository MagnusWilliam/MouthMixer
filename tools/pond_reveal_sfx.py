"""Pond Patrol (Roblox): the hatch reveal hits from the pipeline's brief (RobloxGamePipeline
docs/hq/PondPatrol_reveal_sfx_requests.md). Pond's own sounds, made to sit with the user's Toybox set (C major, toy
instruments) and the pond world: water bloops, bubbles and splashes, kalimba, glockenspiel and celesta, a kazoo
"toy brass", wind chimes and a chorus of cute frog croaks. None of the Breakout reveal sounds are used.
- PondRevealCommon (0.45 s) -> Rare (0.9 s) -> Epic (1.35 s) -> Legendary (2.2 s) -> Mythic (3.2 s): the hit on the
  pop, each longer, fuller and louder than the one before, its transient on sample 0 (timings: pp-feel, from
  Cinematic.luau hatchFor).
- PondRevealTell (0.75 s): the "ooh" before the crack, peaking at 0.55 s, just before the crack at 0.6 s (the code
  pitches it up per tier).
- PondRevealShiny (0.7 s): a glassy ting-ting laid over the hit for a mutation.
- PondEggWobble (0.22 s): a soft wooden tok + water plip for each rock of the egg (-6 dBFS peak; the code pitches it).
Each file starts on its first sample; loudness rises from -13 LUFS (Common) to -9.8 LUFS (Mythic) (about 0.8 LU a tier),
peaks between -1 and -3 dBFS (a fast limiter holds the louder tiers at -1); 44.1 kHz stereo .ogg.
Usage: python tools/pond_reveal_sfx.py [out folder]   (default listening/pond-patrol/)
"""
import html
import json
import sys
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cozy_music as C  # noqa: E402
from build_a_pet_audio import finish_shot, level_shot, loudness  # noqa: E402
from goo_lab_music import _pan, hz  # noqa: E402

from mouthmixer.arrange.render import write_audio  # noqa: E402

SR = C.SR
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "listening" / "pond-patrol"


def _bp(x, lo, hi, order=2):
    return sosfilt(butter(order, [lo, hi], "bandpass", fs=SR, output="sos"), x)


def _lp(x, f, order=2):
    return sosfilt(butter(order, f, "lowpass", fs=SR, output="sos"), x)


def _place(out, x, t, v, pan=0.0):
    i = int(t * SR)
    m = min(len(x), out.shape[1] - i)
    if m > 0:
        out[:, i:i + m] += _pan(x[:m], pan) * (v / 127)


# ---- pond sounds: f(notes [(start s, length s, pitch, vel)], total s) -> (2, n)
def _bloop(f0, d, depth=1.6):
    """One water drop: a sine whose pitch rises fast (the cavity closing) with a quick round decay."""
    n = int(d * 2.2 * SR)
    tt = np.arange(n) / SR
    f = f0 * (1 + depth * (1 - np.exp(-tt / (d * 0.35))))
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.minimum(1, tt / 0.002) * np.exp(-tt / (d * 0.5))
    return x


def bloop(ns, total):
    """A water "bloop": a big drop (pitch from the note, rising ~1.5 octaves), the length from the note."""
    out = np.zeros((2, int(total * SR)), np.float32)
    for t, l, p, v in ns:
        _place(out, _bloop(hz(p), l), t, v, 0)
    return out


def bubbles(ns, total):
    """Pond bubbles: each note is a burst of many tiny drops (high, very short, random pitch and pan), denser at the
    start; the note's pitch is the lowest drop, its length the burst."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(17)
    for t, l, p, v in ns:
        k = max(3, int(l * 40))
        for j in range(k):
            s = t + l * (j / k) ** 1.4 + rng.uniform(0, .01)
            f0 = hz(p) * 2 ** (rng.uniform(0, 2) + 1.5 * (s - t) / max(l, .01))  # rising as the burst goes on
            x = _bloop(f0, rng.uniform(.008, .02), rng.uniform(.6, 1.2))
            _place(out, x * rng.uniform(.4, 1), s, v, rng.uniform(-.8, .8))
    return out


def splash(ns, total):
    """A splash: a burst of water noise (band-passed 1-8 kHz, fast attack, ~the note's length to die away) with a few
    droplets falling back; pitch > 60 is a light shimmer, lower adds a low boom (a big drop into water)."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(23)
    for t, l, p, v in ns:
        n = int(l * SR)
        tt = np.arange(n) / SR
        noise = rng.standard_normal((2, n))
        x = np.stack([_bp(noise[c], 1000, 8000) for c in range(2)]) * np.minimum(1, tt / 0.01) * np.exp(-tt / (l * .3))
        if p <= 60:
            f = 45 + 70 * np.exp(-tt / 0.06)
            boom = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / (l * .35)) * 2.2
            thud = _lp(rng.standard_normal(n), 300) * np.exp(-tt / 0.05) * 2
            x = x * 0.7 + boom + thud
        i = int(t * SR)
        m = min(n, out.shape[1] - i)
        out[:, i:i + m] += x[:, :m] * (v / 127)
        drops = [(t + l * .15 + l * .6 * rng.random(), .03, int(rng.integers(76, 92)), v * .5) for _ in range(6)]
        out += bloop(drops, total) * 0.6
    return out


def croak(ns, total):
    """A cute frog croak ("rib-bit"): a buzzy pulse at the note, two quick bursts, each gliding up a little, through
    two throat formants; a soft 28 Hz flutter gives it the croak."""
    out = np.zeros((2, int(total * SR)), np.float32)
    for t, l, p, v in ns:
        n = int(l * SR)
        tt = np.arange(n) / SR
        f0 = hz(p) * (1 + 0.06 * np.minimum(1, (tt % (l * .45)) / (l * .3)))
        ph = np.cumsum(f0) / SR % 1
        pulse = (ph < 0.18).astype(float) - 0.18
        flutter = 0.55 + 0.45 * np.sign(np.sin(2 * np.pi * 28 * tt))
        bursts = (np.minimum(1, (tt % (l * .45)) / 0.008) * np.clip((l * .4 - tt % (l * .45)) / 0.015, 0, 1)
                  * (tt < l * .9))
        x = (_bp(pulse, 500, 1100) + 0.6 * _bp(pulse, 1500, 2600)) * flutter * bursts
        _place(out, x * 2.5, t, v, 0.2 * np.sin(p))
    return out


def kazoo(ns, total):
    """A kazoo / toy horn: a sawtooth with a little vibrato and a paper buzz, through kazoo formants (a hum through
    a membrane: 600 Hz, 1.3 kHz, 2.6 kHz), a soft attack and release."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(29)
    for t, l, p, v in ns:
        n = int((l + .05) * SR)
        tt = np.arange(n) / SR
        f = hz(p) * (1 + 0.012 * np.sin(2 * np.pi * 5.5 * tt) * np.clip((tt - .12) / .2, 0, 1)) * (
            1 - 0.03 * np.exp(-tt / 0.03))
        ph = np.cumsum(f) / SR % 1
        saw = 2 * ph - 1
        buzz = saw * (1 + 0.35 * _bp(rng.standard_normal(n), 2000, 6000))
        x = _bp(buzz, 450, 800) + 0.8 * _bp(buzz, 1100, 1600) + 0.4 * _bp(buzz, 2300, 3000)
        x *= np.minimum(1, tt / 0.02) * np.clip((l + .05 - tt) / 0.05, 0, 1)
        _place(out, x * 1.8, t, v, -0.1)
    return out


def _bell(f, seconds, decay, ratio=2.76, index=1.6):
    tt = np.arange(int(seconds * SR)) / SR
    idx = index * np.exp(-tt / (decay * 0.5))
    return np.sin(2 * np.pi * f * tt + idx * np.sin(2 * np.pi * f * ratio * tt)) * np.exp(-tt / decay) * np.minimum(
        1, tt / 0.001)


def chimes(ns, total):
    """Wind chimes: a shower of small tubular bells on the pentatonic notes around the note, struck at random over
    its length (thicker at first), each ringing ~0.6 s, panned around."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(37)
    pent = (0, 2, 4, 7, 9, 12, 14, 16)
    for t, l, p, v in ns:
        k = max(4, int(l * 18))
        for j in range(k):
            s = t + l * rng.random() ** 1.6
            q = p + pent[int(rng.integers(len(pent)))]
            x = _bell(hz(q), .7, rng.uniform(.25, .5), 3.98, 0.8)
            _place(out, x * rng.uniform(.4, 1), s, v, rng.uniform(-.8, .8))
    return out


def glints(ns, total):
    """Glassy ting sparkles: very short high FM pings, panned around (the shiny mutation and the sparkle tails)."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(43)
    for t, l, p, v in ns:
        x = _bell(hz(p), .35, .06, 3.5, 1.0)
        _place(out, x, t, v, rng.uniform(-.7, .7))
    return out


def swell(ns, total):
    """A reverse swell: a held chord of soft bells and filtered noise played backwards, rising into the note's end."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(47)
    for t, l, p, v in ns:
        n = int(l * SR)
        x = sum(_bell(hz(p + d), l, l * .45, 2.0, 0.6) for d in (0, 7, 12, 16))
        x = x + 0.6 * _bp(rng.standard_normal(n), 3000, 9000) * np.exp(-np.arange(n) / SR / (l * .4))
        x = x[::-1] * np.minimum(1, np.arange(n)[::-1] / (0.004 * SR))
        i = int(t * SR)
        m = min(n, out.shape[1] - i)
        out[:, i:i + m] += np.stack([x[:m], np.roll(x, 120)[:m]]) * (v / 127)
    return out


def tok(ns, total):
    """A soft hollow wooden "tok" (a toy egg knocked on a lily pad): two damped modes of a small hollow block (the
    note and a little under 1.5x it, slightly inharmonic), a short mallet click, the pitch bending up a touch."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(53)
    n = int(0.12 * SR)
    tt = np.arange(n) / SR
    for t, l, p, v in ns:
        f = hz(p) * (1 + 0.03 * np.minimum(1, tt / 0.04))
        x = (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / 0.022)
             + 0.45 * np.sin(2 * np.pi * np.cumsum(f * 1.47) / SR) * np.exp(-tt / 0.012))
        x += 0.25 * _bp(rng.standard_normal(n), 1500, 6000) * np.exp(-tt / 0.0015)
        _place(out, x * np.minimum(1, tt / 0.0005), t, v, 0)
    return out


def chord(t, l, ps, v):
    return [(t, l, p, v) for p in ps]


# ---- the sounds (seconds): name -> (seconds, loudness LUFS, parts [(instrument, notes, gain dB)], description); the
# loudness rises about 0.8 LU a tier, the peaks stay between -1 and -3 dBFS
def sounds():
    S = {}
    S["PondRevealCommon"] = (0.45, -13.0, [
        (bloop, [(0, .07, 64, 110)], 0),
        ("sfz:kalimba", [(.06, .2, 72, 104), (.14, .3, 79, 110)], -2),
        ("sfz:marimba", [(.06, .15, 72, 90), (.14, .25, 79, 96)], -9)],
        "A water bloop, then two quick kalimba notes up a fifth (C5, G5) with a soft marimba under them. Dry.")
    S["PondRevealRare"] = (0.9, -12.2, [
        (bloop, [(0, .07, 64, 110)], 0),
        ("sfz:glockenspiel", [(.08, .25, 84, 100), (.16, .25, 88, 104), (.24, .6, 91, 110)], -2),
        ("sfz:kalimba", [(.08, .2, 72, 96), (.16, .2, 76, 96), (.24, .5, 79, 104)], -6),
        (bubbles, [(.1, .5, 74, 90)], -9), (splash, [(.06, .5, 80, 70)], -16)],
        "The bloop, a glockenspiel C-E-G going up (doubled on kalimba), a soft bubbly splash shimmer under it.")
    S["PondRevealEpic"] = (1.35, -11.4, [
        (bloop, [(0, .1, 55, 120)], 0), (bubbles, [(.04, .7, 70, 110)], -5),
        ("sfz:glockenspiel", [(.12, .2, 81, 100), (.2, .2, 84, 104), (.28, .2, 88, 104)] + chord(.36, .8, (89, 93, 96), 110), -4),
        ("sfz:celesta_real", chord(.36, .8, (65, 69, 72, 77), 108), -6),
        ("sfz:kalimba", chord(.36, .5, (53, 60, 65), 100), -9),
        (croak, [(.85, .18, 67, 100), (.88, .18, 71, 90), (.91, .18, 74, 90)], -6),
        (croak, [(1.08, .16, 72, 96), (1.11, .16, 76, 86)], -9)],
        "A deeper bloop and a rush of tiny bubbles, a glockenspiel run into a celesta F major chord (lifted to the "
        "subdominant: a little mysterious), then a short chorus of cute frog croaks in harmony.")
    # Legendary and Mythic: the fanfare lands inside the first second (the Toybox jingle starts at the pop too, ducked),
    # then only chimes, glints and a croak, quieter, so the jingle's melody has room
    S["PondRevealLegendary"] = (2.2, -10.6, [
        (splash, [(0, 1.1, 48, 127)], 0), (bubbles, [(.03, .5, 64, 90)], -10),
        (kazoo, [(.12, .12, 67, 110), (.26, .12, 72, 112), (.40, .8, 76, 118)], -2),
        ("sfz:glockenspiel", [(.12, .12, 79, 96), (.26, .12, 84, 100)] + chord(.40, .9, (88, 91, 96), 110), -6),
        ("sfz:kalimba", chord(.40, .8, (48, 55, 60, 64), 110), -6),
        ("sfz:marimba", chord(.40, .5, (60, 64, 67, 72), 104), -9),
        ("kit:cozy", [(.40, .2, 36, 110), (.40, .8, 81, 116)], -9),
        (chimes, [(.42, 1.2, 84, 100)], -7),
        (croak, [(1.25, .2, 67, 100), (1.28, .2, 72, 90)], -7)],
        "A big drop into water (a low splash boom) at sample 0, a kazoo toy-horn fanfare G-C-E going up with "
        "glockenspiel landing at 0.4 s on a C major chord (kalimba, marimba, a triangle), a gold wind-chime shower and "
        "a happy croak at 1.25 s.")
    up = [(.02 + k * .035, .15, p, 80 + k * 2) for k, p in enumerate((72, 74, 76, 79, 81, 84, 86, 88, 91, 93, 96, 98))]
    S["PondRevealMythic"] = (3.2, -9.8, [
        (splash, [(0, 1.5, 50, 127)], -1), (bubbles, [(0, 1.0, 62, 100)], -10),
        ("sfz:folk_harp", [(t, .4, p - 12, v) for t, l, p, v in up], -6),
        ("sfz:glockenspiel", [(t, .2, p, v) for t, l, p, v in up], -8),
        (kazoo, [(.42, .12, 67, 112), (.56, .12, 72, 114), (.70, .12, 76, 116), (.84, .9, 79, 120)], -2),
        (kazoo, [(.84, .9, 72, 100)], -8), (kazoo, [(.84, .9, 76, 100)], -9),
        ("gm:choir", chord(.84, 1.2, (60, 64, 67, 72), 110), -6),
        ("sfz:celesta_real", chord(.84, 1.0, (72, 76, 79, 84), 110), -8),
        ("sfz:kalimba", chord(.84, .9, (48, 55, 60, 64), 110), -7),
        ("kit:cozy", [(.84, .2, 36, 116), (.84, 1.0, 81, 116), (.84, .6, 83, 104)], -9),
        (chimes, [(.9, 1.5, 86, 104)], -8),
        (glints, [(1.0 + k * .08, .1, (96, 100, 103, 108)[k % 4], 80 - 2 * k) for k in range(20)], -12),
        (croak, [(1.9, .2, 72, 90), (1.93, .2, 76, 84), (1.96, .2, 79, 84)], -10)],
        "A big water whoosh at sample 0 with a rainbow run up on harp and glockenspiel, then the full kazoo fanfare "
        "(G-C-E-G, three-part harmony on the top note, landing at 0.84 s) with a choir \"aah\", celesta and kalimba, "
        "then a quieter wind-chime shower, a long glassy sparkle tail and a little three-frog croak.")
    S["PondRevealTell"] = (0.75, -12.0, [
        (bubbles, [(0, .55, 60, 90)], -2),
        (bloop, [(k * .08, .05, 62 + 3 * k, 70 + 6 * k) for k in range(7)], -4),
        ("sfz:ocarina", [(0, .58, 67, 84)], -6),
        (glints, [(.5, .1, 96, 80), (.55, .1, 100, 70)], -10)],
        "Bloops climbing in pitch over rising bubbles and a soft held ocarina G, peaking with a tiny glint at 0.55 s "
        "(the crack lands at 0.6 s), then fading out quietly through the held silhouette.")
    S["PondRevealShiny"] = (0.7, -11.8, [
        (glints, [(0, .1, 100, 110), (.09, .1, 103, 116), (.2, .1, 108, 90), (.26, .1, 105, 80), (.32, .1, 110, 70)], 0),
        ("sfz:glockenspiel", [(0, .3, 88, 100), (.09, .5, 91, 110)], -6)],
        "A bright glassy ting-ting (two FM glints on E7 and G7 doubled on glockenspiel) with sparkles trailing off.")
    S["PondEggWobble"] = (0.22, None, [
        (tok, [(0, .1, 74, 110)], 0), (bloop, [(.045, .025, 86, 70)], -9)],
        "A soft hollow wooden tok (D5, bending up a touch) with a tiny water-drop plip after it; plays on each rock "
        "(the code varies the pitch), so it peaks at -6 dBFS to sit under the Tell.")
    return S


PEAK_ONLY = {"PondEggWobble": -6.0}  # levelled by peak, not loudness (it repeats under everything)


def page(info):
    rows = "".join(
        f'<tr><td><b>{html.escape(i["name"])}</b><br><span class="m">{html.escape(i["desc"])}</span></td>'
        f'<td>{i["seconds"]} s<br><span class="m">{i["lufs"]} LUFS, peak {i["peak_db"]} dBFS</span></td>'
        f'<td><audio controls preload="none" src="{html.escape(i["name"])}.ogg"></audio></td></tr>' for i in info)
    return ('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Pond reveal sounds</title>\n<style>:root{--bg:#eef5f1;--fg:#1b2420;--line:#cfdcd4;--m:#6c7d74}'
            '@media (prefers-color-scheme:dark){:root{--bg:#121816;--fg:#e4ece7;--line:#2f3a35;--m:#8fa098}}'
            'body{font:15px/1.5 system-ui;background:var(--bg);color:var(--fg);max-width:900px;margin:24px auto;'
            'padding:0 16px}table{border-collapse:collapse;width:100%}td{border:1px solid var(--line);padding:8px;'
            'vertical-align:top}.m{color:var(--m);font-size:.9em}audio{width:260px;max-width:100%}</style>\n'
            '<h1>Pond Patrol reveal sounds</h1><p class="m">The hit on the pop for each tier, plus the tell and the '
            'shiny overlay. Play once.</p>\n<table>' + rows + '</table>\n')


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    info = []
    for name, (secs, target, parts, desc) in sounds().items():
        y = finish_shot(C.render(parts, 60, secs, False, -16), secs, PEAK_ONLY.get(name, -1.0), mono=False)
        if name not in PEAK_ONLY:
            y = level_shot(y, target, limit=True)
        write_audio(y, OUT / f"{name}.ogg")
        _, pk, _ = C.check(y, False)
        lu = loudness(np.pad(y, ((0, 0), (0, max(0, int(.45 * SR) - y.shape[1])))))
        info.append({"name": name, "seconds": round(y.shape[1] / SR, 2), "lufs": round(lu, 1), "peak_db": pk,
                     "desc": desc})
        print(info[-1], flush=True)
    (OUT / "info.json").write_text(json.dumps(info, indent=1))
    (OUT / "index.html").write_text(page(info), encoding="utf-8")
