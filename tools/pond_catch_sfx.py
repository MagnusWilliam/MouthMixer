"""Pond Patrol (Roblox): the catch-feedback layers (HQ v7 audio gap audit, 2026-11-04; slots from pp-feel's Feel 5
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
stereo .ogg plus preview/<name>.wav, in listening/pond-patrol/catch/.
Usage: python tools/pond_catch_sfx.py [out folder]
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
from pond_reveal_sfx import _bloop, _bp, _lp, _place, bloop, bubbles, glints  # noqa: E402

from mouthmixer.arrange.render import write_audio  # noqa: E402

SR = C.SR
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "listening" / "pond-patrol" / "catch"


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
    S["CatchStreak"] = (0.6, -3.0, [
        ("sfz:glockenspiel", [(k * .05, .3, p, 96 + 4 * k) for k, p in enumerate((84, 88, 91, 96))], 0),
        ("sfz:kalimba", [(.15, .4, 72, 100), (.15, .4, 79, 96)], -6),
        (bubbles, [(.0, .3, 74, 90)], -10), (glints, [(.2, .1, 103, 80), (.26, .1, 108, 70)], -12)],
        "A catch run: a glockenspiel C-E-G-C up with a kalimba fifth under it, bubbles and two glints.")
    return S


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
        save(y, name)
        _, pk, _ = C.check(y, False)
        lu = loudness(np.pad(y, ((0, 0), (0, max(0, int(.45 * SR) - y.shape[1])))))
        rows.append({"name": name, "seconds": round(y.shape[1] / SR, 3), "lufs": round(float(lu), 1), "peak_db": pk,
                     "desc": desc})
        print(rows[-1]["name"], rows[-1]["seconds"], rows[-1]["lufs"], pk, flush=True)
    (OUT / "info.json").write_text(json.dumps(rows, indent=1))
    (OUT / "index.html").write_text(page(rows), encoding="utf-8")
