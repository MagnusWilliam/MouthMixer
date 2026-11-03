"""Reveal "ta-da" effects for a Roblox collecting game, one per rarity, each clearly bigger than the one before:
- 1 Uncommon (~0.4 s): a tiny two-note sparkle ding.
- 2 Rare (~0.8 s): a bright, clean "ta-da!" chime in C.
- 3 Epic (~1.2 s): a bigger "ta-DAA" in D with brass, a sparkle shimmer on top and a little bass hit.
- 4 Legendary (~2 s): a snare roll and reverse cymbal, then a brassy fanfare hit in E-flat, coins and sparkles raining.
- 5 Mythic (~3 s): an epic riser, a deep cinematic boom, then a choir + brass + strings swell in E with bells.
- 6 Glitch mutation (~1.5 s): a digital stutter and a broken pitch sweep, then a ta-da (the rare jackpot).
Common keeps the game's own catch sound. Every file is cut to its length with a short fade and levelled, the louder
the rarer. Tempo is 60 BPM, so every time below is in seconds.
Usage: python tools/reveal_sfx.py [out folder]   (default listening/reveal-sfx/)
"""
import html
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cozy_music as C  # noqa: E402
from goo_lab_music import _pan, hz, riser  # noqa: E402

from mouthmixer.arrange.render import write_audio  # noqa: E402

SR = C.SR
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "listening" / "reveal-sfx"


# ---- sounds made here: f(notes [(start s, length s, pitch, vel)], total s) -> (2, n)
def sparkle(ns, total):
    """Sparkles: short high sine pings (a little 3rd partial, fast decay), each panned at random."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(11)
    for t, l, p, v in ns:
        n = int(0.35 * SR)
        tt = np.arange(n) / SR
        ph = 2 * np.pi * hz(p) * tt
        x = (np.sin(ph) + 0.15 * np.sin(3.01 * ph)) * np.exp(-tt / 0.07) * np.minimum(1, tt / 0.0008)
        i = int(t * SR)
        m = min(n, out.shape[1] - i)
        if m > 0:
            out[:, i:i + m] += _pan(x[:m], rng.uniform(-.8, .8)) * (v / 127)
    return out


def coins(ns, total):
    """Coins: the two-note square-wave "bling" (a short note, then a fourth up held), panned around."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(5)
    for t, l, p, v in ns:
        n = int(0.3 * SR)
        tt = np.arange(n) / SR
        f = np.where(tt < 0.045, hz(p), hz(p + 5))
        sq = np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * 0.5
        x = sq * np.where(tt < 0.045, 1, np.exp(-(tt - 0.045) / 0.08)) * np.minimum(1, tt / 0.001)
        i = int(t * SR)
        m = min(n, out.shape[1] - i)
        if m > 0:
            out[:, i:i + m] += _pan(x[:m], rng.uniform(-.7, .7)) * (v / 127)
    return out


def boom(ns, total):
    """A cinematic boom: a sine falling from 70 Hz to 32 Hz over a second with a long decay, a soft click on top and
    a low noise thump."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(9)
    for t, l, p, v in ns:
        n = int(min(l, 2.5) * SR)
        tt = np.arange(n) / SR
        f = 32 + 38 * np.exp(-tt / 0.25)
        sub = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / 0.9) * np.minimum(1, tt / 0.003)
        noise = np.convolve(rng.standard_normal(n), np.ones(40) / 40, "same") * np.exp(-tt / 0.08) * 1.5
        x = sub + noise
        i = int(t * SR)
        m = min(n, out.shape[1] - i)
        out[:, i:i + m] += np.stack([x[:m], x[:m]]) * (v / 127)
    return out


def glitch(ns, total):
    """A digital glitch: a square-wave arpeggio chopped into stutters that repeat, skip and jump octaves, crushed to
    8 bits and a low sample rate, with bursts of noise, and a pitch sweep that tears down then up."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(13)
    for t, l, p, v in ns:
        n = int(l * SR)
        tt = np.arange(n) / SR
        arp = p + np.array([0, 4, 7, 12, 7, 4])[(tt / 0.035).astype(int) % 6]
        sweep = np.where(tt < l * 0.55, 24 * (tt / (l * 0.55)), 24 - 36 * np.clip((tt - l * 0.55) / (l * 0.45), 0, 1) ** 0.5)
        pitch = np.where(tt < l * 0.4, arp, p + sweep)
        x = np.sign(np.sin(2 * np.pi * np.cumsum(hz(pitch)) / SR)) * 0.5
        # stutter: chop into 30-70 ms slices, some repeated (the "skip"), some silenced, some an octave up
        y = np.zeros(n)
        k = 0
        while k < n:
            s = int(rng.uniform(0.03, 0.07) * SR)
            src = max(0, k - s) if rng.random() < 0.35 else k
            seg = x[src:src + s]
            if rng.random() < 0.2:
                seg = seg * 0
            elif rng.random() < 0.2:
                seg = np.repeat(seg[::2], 2)[:len(seg)]
            y[k:k + len(seg)] = seg[:n - k]
            k += s
        hold = int(SR / 6000)  # sample-rate crush
        y = np.repeat(y[::hold], hold)[:n]
        y = np.round(y * 16) / 16
        bursts = rng.standard_normal(n) * (np.sin(2 * np.pi * 7 * tt) > 0.85) * 0.3
        env = np.minimum(1, tt / 0.005) * np.clip((l - tt) / 0.02, 0, 1)
        z = (y + bursts) * env
        i = int(t * SR)
        m = min(n, out.shape[1] - i)
        out[:, i:i + m] += np.stack([z[:m], np.roll(z, 90)[:m]]) * (v / 127)
    return out


# ---- the effects: (target seconds, parts [(instrument, notes [(start, len, pitch, vel)], gain dB)], RMS dB, desc)
def chord(t, l, ps, v):
    return [(t, l, p, v) for p in ps]


def effects():
    S = {}
    S["1 Uncommon"] = (0.4, [
        ("sfz:glockenspiel", [(0, .1, 88, 96), (.07, .3, 95, 104)], 0),
        (sparkle, [(.07, .1, 103, 70), (.11, .1, 107, 60)], -10)], -21.0,
        "Two glockenspiel notes (E7, B7) a hair apart and a couple of sparkles on top.")
    S["2 Rare"] = (0.8, [
        ("sfz:glockenspiel", [(0, .1, 79, 96)] + chord(.14, .6, (84, 88, 91), 104), 0),
        ("sfz:xylophone", [(0, .1, 67, 96)] + chord(.14, .4, (72, 76, 79), 104), -6),
        ("ekey:celesta", chord(.14, .6, (72, 76, 79, 84), 110), -6),
        ("kit:cozy", [(.14, .5, 81, 100)], -14),
        (sparkle, [(.18 + k * .04, .1, 96 + 2 * k, 70) for k in range(5)], -12)], -19.5,
        "Ta (G) - da! (a C major chord) on glockenspiel, xylophone and celesta, a triangle and a little sparkle run up.")
    S["3 Epic"] = (1.2, [
        ("gm:brass_section", [(0, .12, 69, 96)] + chord(.18, .9, (62, 66, 69, 74), 106), -4),
        ("sfz:glockenspiel", [(0, .12, 81, 96)] + chord(.18, .9, (86, 90, 93), 110), -4),
        ("ekey:celesta", chord(.18, .9, (74, 78, 81, 86), 110), -9),
        ("sfz:tuba", [(.18, .8, 38, 110)], -6), ("gm:timpani", [(.18, .8, 38, 120)], -6),
        ("kit:cozy", [(.18, .2, 36, 120), (.18, .6, 49, 105), (.18, .5, 81, 110)], -6),
        ("gm:tinker_bell", [(.22, .8, 98, 90)], -14),
        (sparkle, [(.2 + k * .035, .1, (98, 102, 105, 110, 102, 105, 110, 114)[k % 8], 80) for k in range(16)], -9)],
        -17.5,
        "Ta - DAA in D: brass, glockenspiel and celesta on a big D major chord, a tuba + timpani + kick bass hit, a crash, "
        "and a shimmer of sparkles rising over it.")
    roll = [(k * .05, .06, 38, int(25 + 60 * (k / 16) ** 2)) for k in range(16)]
    hitc = (63, 67, 70, 75)
    S["4 Legendary"] = (2.0, [
        ("kit:cozy", roll + [(.85, .2, 36, 124), (.85, .8, 49, 124), (.85, .8, 57, 115), (.85, .5, 81, 115)], -4),
        ("gm:reverse_cymbal", [(0, .85, 61, 100)], -14), (riser, [(0, .85, 60, 100)], -17),
        ("gm:trumpet", [(.6, .1, 70, 104), (.7, .1, 70, 104), (.85, 1.1, 75, 112)], -5),
        ("gm:brass_section", [(.6, .1, 63, 100), (.7, .1, 63, 100)] + chord(.85, 1.1, (51,) + hitc, 112), -3),
        ("gm:orchestra_hit", chord(.85, .4, (63, 75), 110), -9),
        ("sfz:tuba", [(.85, 1, 39, 118)], -5), ("gm:timpani", [(.85, 1, 39, 124)], -4),
        ("sfz:glockenspiel", chord(.85, 1, (87, 91, 94), 110), -8),
        (coins, [(.95 + k * .06 + .02 * np.sin(k * 2.3), .1, (83, 86, 88, 91)[k % 4], 80) for k in range(14)], -10),
        (sparkle, [(.9 + k * .045, .1, 96 + (k * 7) % 18, 80) for k in range(22)], -10)], -16.0,
        "A snare roll, reverse cymbal and riser for 0.85 s, then trumpets ta-ta-DAAA into a big brass E-flat chord with "
        "an orchestra hit, tuba, timpani, a crash and sleigh bells, coins and sparkles raining down.")
    swell = (52, 59, 64, 68, 71, 76, 80)
    S["5 Mythic"] = (3.0, [
        (riser, [(0, 1.25, 52, 120)], -6), ("gm:reverse_cymbal", [(0, 1.25, 61, 120)], -6),
        ("gm:taiko", [(1.15 * (1 - (1 - k / 14) ** 1.6), .2, 50, int(50 + 70 * k / 13)) for k in range(14)], -8),
        ("gm:tremolo_strings", chord(.2, 1.05, (52, 59, 64), 70), -14),
        (boom, [(1.25, 2.5, 28, 127)], 0), ("gm:taiko", [(1.25, 1, 41, 127)], -2), ("gm:timpani", [(1.25, 1.5, 40, 127)], -3),
        ("gm:orchestra_hit", chord(1.25, .5, (52, 64), 120), -6),
        ("kit:cozy", [(1.25, 1.5, 49, 127), (1.25, 1.5, 57, 120)], -6),
        ("gm:choir", chord(1.35, 1.65, swell[1:], 112), -4), ("gm:brass_section", chord(1.3, 1.7, swell, 112), -4),
        ("gm:strings", chord(1.3, 1.7, swell, 100), -8), ("sfz:tuba", [(1.25, 1.7, 40, 120)], -6),
        ("gm:tubular_bells", chord(1.35, 1.6, (76, 80, 83), 115), -9),
        ("ekey:bells", chord(1.35, 1.6, (88, 92, 95), 110), -12),
        (sparkle, [(1.4 + k * .05, .1, 96 + (k * 5) % 20, 80) for k in range(30)], -11)], -14.5,
        "A long riser, reverse cymbal and taiko roll speeding up for 1.25 s, then a deep boom (falling sub + taiko + "
        "timpani + orchestra hit + crash) and a choir, brass and strings swell on E major with tubular bells and a "
        "shower of sparkles.")
    S["6 Glitch mutation"] = (1.5, [
        (glitch, [(0, .75, 72, 110)], -2),
        ("synth:chip_pulse", [(.78, .1, 76, 104)] + chord(.9, .55, (79, 83, 86), 110), -4),
        ("sfz:glockenspiel", [(.78, .1, 88, 96)] + chord(.9, .55, (91, 95, 98), 110), -6),
        ("gm:brass_section", chord(.9, .55, (55, 59, 62, 67), 104), -7),
        ("kit:cozy", [(.9, .2, 36, 120), (.9, .5, 49, 110)], -7), ("sfz:tuba", [(.9, .5, 43, 110)], -8),
        (sparkle, [(.95 + k * .03, .1, 100 + (k * 3) % 14, 80) for k in range(12)], -11)], -16.5,
        "A square-wave arpeggio torn into stutters (repeats, skips, octave jumps, 8-bit crush, noise bursts, a sweep up "
        "and down), then a chiptune + glockenspiel + brass ta-da in G with a kick, crash and sparkles.")
    return S


def finish(y, seconds, level_db):
    """Cut to the length with a fade over the last 30%, then level to the RMS target under a -1 dBFS ceiling."""
    from pedalboard import Limiter

    n = int(seconds * SR)
    y = np.pad(y, ((0, 0), (0, max(0, n - y.shape[1]))))[:, :n].copy()
    f = int(n * 0.3)
    y[:, -f:] *= np.linspace(1, 0, f) ** 2
    raw, g = y, 10 ** (level_db / 20) / (np.sqrt(np.mean(y ** 2)) + 1e-9)
    for _ in range(5):
        y = Limiter(threshold_db=-3, release_ms=60)(raw * g, SR) * np.float32(10 ** (-1 / 20))
        g *= 10 ** (level_db / 20) / (np.sqrt(np.mean(y ** 2)) + 1e-9)
    return y


def page(info):
    rows = "".join(
        f'<tr><td><b>{html.escape(i["name"][2:])}</b><br><span class="m">{html.escape(i["desc"])}</span></td>'
        f'<td>{i["seconds"]} s<br><span class="m">{i["rms_db"]} dB RMS</span></td>'
        f'<td><audio controls src="{html.escape(i["name"])}.ogg"></audio></td></tr>' for i in info)
    return ('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Reveal sounds</title>\n<style>body{font:15px/1.5 system-ui;background:#f3f1ec;color:#1d1c1a;'
            'max-width:900px;margin:24px auto;padding:0 16px}\n@media (prefers-color-scheme:dark){body{background:#141312;'
            'color:#ebe8e2}td{border-color:#36332f!important}}\ntable{border-collapse:collapse;width:100%}td{border:1px solid '
            '#d8d3ca;padding:8px;vertical-align:top}.m{color:#857f75;font-size:.9em}audio{width:260px;max-width:100%}'
            '</style>\n<h1>Reveal sounds</h1><p class="m">One "ta-da" per rarity, each longer, bigger and louder than the '
            'one before (Common keeps the catch sound). Files (.ogg) upload straight to Roblox; play once, not looped.</p>'
            '\n<table>' + rows + '</table>\n')


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    info = []
    for name, (secs, parts, level, desc) in effects().items():
        y = finish(C.render(parts, 60, secs, False, level), secs, level)
        write_audio(y, OUT / f"{name}.ogg")
        rms, pk, _ = C.check(y, False)
        info.append({"name": name, "seconds": round(y.shape[1] / SR, 2), "desc": desc, "rms_db": rms, "peak_db": pk})
        print(name, round(y.shape[1] / SR, 2), "s rms", rms, "peak", pk, flush=True)
    (OUT / "info.json").write_text(json.dumps(info, indent=1))
    (OUT / "index.html").write_text(page(info), encoding="utf-8")
