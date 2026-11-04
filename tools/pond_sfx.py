"""Pond Patrol (Roblox): Pond's own SFX set (HQ v7, 2026-11-04): the catch-feedback layers (slots from pp-feel's Feel 5
Audio.luau, which plays Roblox stand-ins for them). Pond's own sounds, from the same pond as the reveal set
(tools/pond_reveal_sfx.py): water bloops and plips, bubbles, kalimba and glockenspiel in C major, a wet frog tongue.
None of Breakout's, Build a Pet's or Candy Core's sounds are used.
- Tongue_1..3: the frog's tongue flicking out, a wet "thwip" (frequent: soft).
- CatchPop_1..3: the grab, a bright bubble pop with a kalimba/glockenspiel C6 (the code climbs its pitch a step per catch
  in a run, Vfx.catchPitch, so every variant sits on the same root).
- CatchLand_1..3: the catch landing in the jar / the frog's mouth, a soft water plip and a tiny glass tink.
- Whoosh_1..2: the net's fast arc, a quiet airy swish. NetSwing_1..2: the full net swing, a reedy swish with a whip.
- CatchStreak: a short rising glockenspiel flourish for a long catch run (optional; the trigger is pp-feel's call).
Each starts on its first sample, peaks at the level in the table (soft for the frequent ones) and never clips; 44.1 kHz
stereo .ogg plus preview/<name>.wav, in listening/pond-patrol/sfx/ (file = Pond + key).
Usage: python tools/pond_sfx.py [out folder]
"""
import html
import json
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cozy_music as C  # noqa: E402
from build_a_pet_audio import finish_shot, loudness  # noqa: E402
from goo_lab_music import hz  # noqa: E402
from pond_reveal_sfx import _bloop, _bp, _lp, _place, bloop, bubbles, chimes, chord, croak, glints, kazoo, splash, tok  # noqa: E402

from mouthmixer.arrange.render import write_audio  # noqa: E402

SR = C.SR
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "listening" / "pond-patrol" / "sfx"
PREFIX = "Pond"  # file (and inventory) name = Pond + key, unique across the user's games


def thwip(seed):
    """A frog tongue: a wet smack (a short low-passed noise tick), then a fast upward pitch flick (a sine from ~250 Hz to
    ~1.4 kHz in 45 ms, the tongue stretching) with a little damp rattle. `seed` makes each variant its own."""
    def f(ns, total):
        out = np.zeros((2, int(total * SR)), np.float32)
        rng = np.random.default_rng(seed)
        for t, l, p, v in ns:
            n = int(l * SR)
            tt = np.arange(n) / SR
            top = hz(p) * rng.uniform(0.9, 1.1)
            fr = 250 + (top - 250) * (1 - np.exp(-tt / rng.uniform(0.012, 0.018)))
            flick = np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.exp(-tt / 0.03) * np.minimum(1, tt / 0.003)
            smack = _lp(rng.standard_normal(n), 2200) * np.exp(-tt / 0.004) * 1.2
            wet = _bp(rng.standard_normal(n), 2500, 7000) * np.exp(-tt / 0.012) * (1 + np.sin(2 * np.pi * 90 * tt)) * 0.15
            _place(out, smack + flick + wet, t, v, rng.uniform(-.15, .15))
        return out
    return f


def swish(seed, reed=False):
    """A net through the air: noise whose bright spot sweeps 2.5 octaves up and back over the note (smooth crossfades
    across half-octave bands), swelling in and out; `reed` adds the mesh's whistle and a small whip at the end."""
    def f(ns, total):
        out = np.zeros((2, int(total * SR)), np.float32)
        rng = np.random.default_rng(seed)
        for t, l, p, v in ns:
            n = int(l * SR)
            tt = np.arange(n) / SR
            u = tt / l
            centre = 1.0 + 2.5 * np.sin(np.pi * np.clip(u * rng.uniform(.9, 1.1), 0, 1))
            noise = rng.standard_normal(n)
            x = np.zeros(n)
            for k in range(10):
                lo = 400 * 2 ** (k / 2 - 0.25)
                x += _bp(noise, lo, min(lo * 2 ** 0.5, 18000)) * np.exp(-((k / 2 - centre) ** 2) / (2 * 0.5 ** 2))
            x *= np.sin(np.pi * np.clip(u, 0, 1)) ** 1.2
            if reed:
                fw = hz(p) * (1 + 0.5 * np.sin(np.pi * u))
                x += 0.12 * np.sin(2 * np.pi * np.cumsum(fw) / SR) * np.sin(np.pi * u) ** 2
                w = int(0.7 * n)
                x[w:] += _bp(rng.standard_normal(n - w), 2000, 9000) * np.exp(-np.arange(n - w) / SR / 0.006) * 0.8
            out[:, int(t * SR):int(t * SR) + n] += np.stack([x, np.roll(x, 70)])[:, :out.shape[1] - int(t * SR)] * (v / 127)
        return out
    return f


def plip(ns, total):
    """A small drop into the jar: a tiny high bloop and a soft glass tink a hair later."""
    out = np.zeros((2, int(total * SR)), np.float32)
    for t, l, p, v in ns:
        _place(out, _bloop(hz(p), l, 1.2), t, v, 0)
    return out


def slosh(ns, total):
    """A net full of water: a weighty low body thump (pitch dropping), a wet low-passed noise slosh and a few drips."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(29)
    for t, l, p, v in ns:
        n = int(l * SR)
        tt = np.arange(n) / SR
        body = np.sin(2 * np.pi * np.cumsum(hz(p) * (1 + 1.2 * np.exp(-tt / 0.018))) / SR) * np.exp(-tt / (l * .3)) * 1.4
        wet = _lp(rng.standard_normal(n), 1400) * np.exp(-tt / (l * .25)) * (1 + 0.6 * np.sin(2 * np.pi * 22 * tt))
        _place(out, (body + wet) * np.minimum(1, tt / 0.0006), t, v, 0)
        for j in range(4):
            drip = _bloop(hz(int(rng.integers(76, 88))), .02, 1.0) * .3
            _place(out, drip, t + l * (.3 + .5 * rng.random()), v, rng.uniform(-.6, .6))
    return out


def bonk(ns, total):
    """A shell bonk: a hollow knock (two damped inharmonic modes) and a comic boing sliding down a fifth."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(31)
    for t, l, p, v in ns:
        n = int(l * SR)
        tt = np.arange(n) / SR
        f = hz(p)
        knock = np.sin(2 * np.pi * f * 2.3 * tt) * np.exp(-tt / 0.02) + 0.6 * np.sin(2 * np.pi * f * 3.9 * tt) * np.exp(-tt / 0.01)
        fb = f * (1 - 0.33 * np.minimum(1, tt / l)) * (1 + 0.04 * np.sin(2 * np.pi * 28 * tt))
        boing = np.sin(2 * np.pi * np.cumsum(fb) / SR) * np.exp(-tt / (l * .4))
        click = _bp(rng.standard_normal(n), 2000, 8000) * np.exp(-tt / 0.001) * 0.5
        _place(out, (knock + 0.8 * boing + click) * np.minimum(1, tt / 0.0005), t, v, 0)
    return out


def bubpop(ns, total):
    """A bubble popping: a round blip (pitch up fast), a pop click and a whisper of air."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(37)
    for t, l, p, v in ns:
        x = _bloop(hz(p), l * .4, 2.0)
        tt = np.arange(len(x)) / SR
        x = x + _bp(rng.standard_normal(len(x)), 3000, 12000) * np.exp(-tt / 0.0015) * 0.6
        _place(out, x, t, v, rng.uniform(-.2, .2))
    return out


# ---- name -> (seconds, peak dBFS, parts, description)
def sounds():
    S = {}
    for k, (p, seed) in enumerate(((84, 3), (86, 5), (82, 7)), 1):
        S[f"Tongue_{k}"] = (0.12, -6.0, [(thwip(seed), [(0, .1, p, 120)], 0)],
                            "The tongue flicks out: a wet smack and a quick upward thwip. Frequent, so it's soft.")
    pops = [
        # the bloop is short and under the kalimba, so the pop's pitch reads as C6 (its sweep stays below it)
        [(bloop, [(0, .025, 67, 120)], -9), ("sfz:kalimba", [(.004, .15, 84, 112)], 0)],
        [(bloop, [(0, .025, 69, 116)], -9), ("sfz:glockenspiel", [(.004, .15, 84, 100)], -3),
         ("sfz:kalimba", [(.004, .12, 84, 100)], -2)],
        [(bloop, [(0, .02, 65, 116)], -9), ("sfz:kalimba", [(.004, .15, 84, 110)], 0),
         ("sfz:glockenspiel", [(.004, .12, 96, 90)], -12)],
    ]
    for k, parts in enumerate(pops, 1):
        S[f"CatchPop_{k}"] = (0.18, -3.0, parts, "The grab: a bright bubble pop on a kalimba C6 (the code climbs "
                                                  "its pitch per catch in a run; every variant is on C).")
    for k, (p, tink) in enumerate(((86, 103), (88, 105), (84, 100)), 1):
        S[f"CatchLand_{k}"] = (0.15, -9.0, [(plip, [(0, .03, p, 110)], 0), (glints, [(.03, .1, tink, 70)], -12)],
                               "Into the jar: a soft water plip and a tiny glass tink.")
    for k, seed in enumerate((11, 13), 1):
        S[f"Whoosh_{k}"] = (0.25, -10.0, [(swish(seed), [(0, .24, 72, 110)], 0)],
                            "The net's fast arc: a quiet airy swish (at most one per 0.3 s).")
    for k, (p, seed) in enumerate(((79, 17), (76, 19)), 1):
        S[f"NetSwing_{k}"] = (0.3, -4.0, [(swish(seed, reed=True), [(0, .28, p, 124)], 0)],
                              "The full net swing: a reedy swish with the mesh whistling and a small whip at the end.")
    S["CatchStreak"] = (0.6, -8.0, [
        ("sfz:glockenspiel", [(k * .05, .3, p, 96 + 4 * k) for k, p in enumerate((84, 88, 91, 96))], 0),
        ("sfz:kalimba", [(.15, .4, 72, 100), (.15, .4, 79, 96)], -6),
        (bubbles, [(.0, .3, 74, 90)], -10), (glints, [(.2, .1, 103, 80), (.26, .1, 108, 70)], -12)],
        "A catch run (pp-feel: once at the 5th catch and again at the 10th, with the x5!/x10! popup, 0.12 s after "
        "that catch's pop): a glockenspiel C-E-G-C up with a kalimba fifth under it, bubbles and two glints. Peaks at "
        "-8 dBFS, under the pop.")
    # ---- the net catch by rarity (HQ v7): juicy and weighty, done before CatchLand lands 0.42 s after the pop
    S["NetCatch_1"] = (0.32, -3.0, [
        (swish(23), [(0, .1, 74, 90)], -8), (slosh, [(0, .25, 45, 120)], 0), (bloop, [(.01, .05, 69, 110)], -4),
        ("sfz:marimba", [(.02, .12, 76, 104), (.07, .2, 84, 110)], -5)],
        "Tier 1 (Common): the net scoops it: a wet water slosh with a body thump, a bloop and a marimba E-C up.")
    S["NetCatch_2"] = (0.38, -2.0, [
        (slosh, [(0, .3, 41, 124)], 0), (splash, [(0, .3, 72, 90)], -10), (bubbles, [(.02, .25, 72, 100)], -8),
        ("sfz:glockenspiel", [(.03, .12, 84, 104), (.08, .12, 88, 106), (.13, .25, 91, 110)], -5),
        ("sfz:kalimba", [(.13, .2, 72, 104)], -7)],
        "Tier 2 (Rare / Epic): a heavier slosh, a splash of bubbles and a glockenspiel C-E-G with a kalimba C under it.")
    S["NetCatch_3"] = (0.4, -1.0, [
        (slosh, [(0, .35, 36, 127)], 0), (splash, [(0, .38, 50, 110)], -6), (bubbles, [(.02, .3, 70, 110)], -9),
        ("sfz:glockenspiel", [(.03, .1, 84, 106), (.07, .1, 88, 108), (.11, .1, 91, 110), (.15, .25, 96, 116)], -4),
        ("sfz:kalimba", chord(.15, .25, (60, 67, 72), 110), -6),
        (glints, [(.18, .1, 103, 90), (.24, .1, 108, 80)], -10)],
        "Tier 3 (Legendary / Mythic): a deep, weighty water boom, a big splash, glockenspiel C-E-G-C onto a kalimba C "
        "chord and two glints. Still clear of CatchLand at 0.42 s.")
    # ---- the rest of Pond's stand-ins (HQ v7: no more victory.wav / clickfast reuse)
    for k, p in enumerate((62, 59), 1):
        S[f"Bonk_{k}"] = (0.28, -3.0, [(bonk, [(0, .25, p, 124)], 0), (tok, [(0, .1, p + 12, 100)], -6)],
                          "A shell bonk (a beetle's shell, or a locked gate's doors): a hollow knock with a comic "
                          "downward boing.")
    for k, p in enumerate((74, 77), 1):
        S[f"Pop_{k}"] = (0.16, -4.0, [(bubpop, [(0, .12, p, 120)], 0), (bubbles, [(.01, .08, p + 5, 80)], -12)],
                         "A bubble pops: a round blip and a tiny spray of droplets.")
    S["Buy"] = (0.45, -3.0, [
        (plip, [(0, .03, 79, 110)], -2), ("sfz:marimba", [(.01, .12, 79, 104), (.07, .3, 84, 112)], 0),
        ("sfz:glockenspiel", [(.07, .3, 96, 90)], -10), (glints, [(.1, .1, 103, 80)], -14)],
        "A purchase or any confirmed action: a water plip and a bright marimba G-C with a glockenspiel sparkle on top. "
        "Frequent, so it's short.")
    S["Quest"] = (1.0, -2.0, [
        ("sfz:kalimba", [(0, .12, 72, 104), (.1, .12, 76, 106), (.2, .12, 79, 108)] + chord(.3, .6, (72, 76, 79, 84), 112), 0),
        ("sfz:glockenspiel", [(.3, .5, 88, 100), (.3, .5, 91, 100)], -7),
        ("sfz:marimba", chord(.3, .5, (48, 55), 104), -6),
        (bloop, [(0, .05, 67, 100)], -8), (croak, [(.62, .18, 79, 90)], -12), (chimes, [(.34, .6, 86, 90)], -12)],
        "A quest done: a kalimba C-E-G up onto a C major chord, glockenspiel on top, a marimba bass, wind chimes and a "
        "small happy croak.")
    S["Unlock"] = (1.4, -2.0, [
        (splash, [(0, .7, 52, 116)], -3),
        ("sfz:celesta_real", [(.05 + k * .06, .3, p, 96 + 3 * k) for k, p in enumerate((67, 72, 76, 79, 84))], -2),
        ("sfz:marimba", chord(.35, .9, (48, 55, 60, 64), 112), -5),
        ("sfz:glockenspiel", chord(.35, .9, (88, 91, 96), 104), -7),
        (chimes, [(.38, 1.0, 86, 100)], -9), (bubbles, [(.0, .4, 64, 90)], -12)],
        "A habitat, area or research unlocks: a splash, a celesta G-C-E-G-C climbing onto a C major chord with marimba "
        "and glockenspiel, then a chime shower.")
    gl = [(.02 + k * .045, .3, p, 80 + 2 * k) for k, p in enumerate((60, 64, 67, 72, 76, 79, 84, 88, 91, 96))]
    S["Restore"] = (1.8, -2.0, [
        ("sfz:folk_harp", gl, 0), (bubbles, [(0, .8, 60, 96)], -10),
        ("gm:choir", chord(.45, 1.2, (60, 64, 67, 72), 104), -7),
        ("sfz:celesta_real", chord(.45, 1.0, (72, 76, 79, 84), 104), -7),
        ("sfz:kalimba", chord(.45, .8, (48, 55, 60), 108), -6),
        (glints, [(.6 + k * .1, .1, (96, 100, 103, 108)[k % 4], 76 - 3 * k) for k in range(8)], -12)],
        "The pond gets restored a tier: a harp glissando up through C major over rising bubbles, a soft choir and "
        "celesta C chord, and sparkles.")
    S["HatchJingle"] = (1.2, -2.0, [
        (bloop, [(0, .06, 64, 110)], -4),
        ("sfz:ocarina", [(.05, .12, 67, 100), (.17, .12, 72, 104), (.29, .5, 79, 110)], 0),
        ("sfz:glockenspiel", [(.05, .1, 79, 96), (.17, .1, 84, 100), (.29, .5, 91, 108)], -6),
        ("sfz:kalimba", chord(.29, .6, (48, 55, 60, 64), 108), -7),
        (glints, [(.32, .1, 103, 80), (.4, .1, 108, 70)], -12)],
        "Hatch (separate from the PondReveal hit; also plays when a frog mutates): a little ocarina G-C-G ta-da with "
        "glockenspiel and a kalimba C chord. Short so it sits after the reveal hit.")
    S["Revive"] = (0.9, -3.0, [
        (bubbles, [(0, .4, 60, 96)], -6),
        ("sfz:kalimba", [(.05 + k * .07, .3, p, 96 + 4 * k) for k, p in enumerate((60, 64, 67, 72))], 0),
        ("sfz:glockenspiel", [(.26, .4, 84, 96)], -8)],
        "Back on your feet: rising bubbles under a kalimba C-E-G-C climbing up, a glockenspiel C to finish.")
    S["Fanfare"] = (2.2, -2.5, [
        (splash, [(0, 1.0, 48, 124)], -2),
        (kazoo, [(.1, .12, 67, 110), (.24, .12, 67, 110), (.38, .12, 72, 112), (.6, 1.0, 76, 118)], -2),
        (kazoo, [(.6, 1.0, 72, 100)], -8),
        ("sfz:glockenspiel", [(.1, .1, 79, 96), (.24, .1, 79, 96), (.38, .1, 84, 100)] + chord(.6, 1.0, (88, 91, 96), 110), -6),
        ("sfz:marimba", chord(.6, 1.0, (48, 55, 60, 64), 112), -5),
        ("kit:cozy", [(.6, .2, 36, 116), (.6, 1, 49, 112)], -8),
        (chimes, [(.65, 1.4, 86, 100)], -9), (croak, [(1.4, .2, 72, 96), (1.43, .2, 76, 86), (1.46, .2, 79, 86)], -9)],
        "A boss is beaten: a splash, the kazoo toy-horn G-G-C-E victory call with glockenspiel onto a C major chord, a "
        "crash, wind chimes and a three-frog cheer.")
    return S


SLOT = {"HatchJingle": "Hatch"}  # file key -> Audio.sounds key where they differ (variants _N share their slot)


def slot(key):
    if key.startswith("NetCatch_"):  # one slot per tier (pp-feel: NetCatch1..3, picked by the best bug's value)
        return "NetCatch" + key[-1]
    return SLOT.get(key, key.split("_")[0])


def save(y, name):
    y = np.asarray(y, np.float32)
    (OUT / "preview").mkdir(parents=True, exist_ok=True)
    for final in (OUT / f"{name}.ogg", OUT / "preview" / f"{name}.wav"):
        tmp = final.with_name(f".{final.stem}.tmp{final.suffix}")
        write_audio(y, tmp)
        os.replace(tmp, final)


def page(info):
    rows = "".join(
        f'<tr><td><b>{html.escape(i["name"])}</b><br><span class="m">{html.escape(i["desc"])}</span></td>'
        f'<td>{i["seconds"]} s<br><span class="m">{i["lufs"]} LUFS, peak {i["peak_db"]} dBFS</span></td>'
        f'<td><audio controls preload="metadata" src="{html.escape(i["name"])}.ogg"></audio></td></tr>' for i in info)
    return ('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Pond catch sounds</title>\n<style>:root{--bg:#eef5f1;--fg:#1b2420;--line:#cfdcd4;--m:#6c7d74}'
            '@media (prefers-color-scheme:dark){:root{--bg:#121816;--fg:#e4ece7;--line:#2f3a35;--m:#8fa098}}'
            'body{font:15px/1.5 system-ui;background:var(--bg);color:var(--fg);max-width:900px;margin:24px auto;'
            'padding:0 16px}table{border-collapse:collapse;width:100%}td{border:1px solid var(--line);padding:8px;'
            'vertical-align:top}.m{color:var(--m);font-size:.9em}audio{width:260px;max-width:100%}</style>\n'
            '<h1>Pond Patrol catch sounds</h1><p class="m">Tongue, pop, land; the net\'s swish and swing.</p>\n'
            '<table>' + rows + '</table>\n')


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for name, (secs, peak, parts, desc) in sounds().items():
        y = finish_shot(C.render(parts, 60, secs, False, -16), secs, peak, mono=False, fade=0.3)
        save(y, PREFIX + name)
        _, pk, _ = C.check(y, False)
        lu = loudness(np.pad(y, ((0, 0), (0, max(0, int(.45 * SR) - y.shape[1])))))
        rows.append({"name": PREFIX + name, "slot": slot(name), "game": "Pond Patrol", "seconds": round(y.shape[1] / SR, 3),
                     "loop": False, "lufs": round(float(lu), 1), "peak_db": pk, "desc": desc})
        print(rows[-1]["name"], rows[-1]["seconds"], rows[-1]["lufs"], pk, flush=True)
    (OUT / "info.json").write_text(json.dumps(rows, indent=1))
    (OUT / "index.html").write_text(page(rows), encoding="utf-8")
