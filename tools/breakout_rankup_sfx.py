"""Breakout (the goo lab): a dedicated rank-up sound (bl-feel-2 / HQ v7, 2026-11-04) for the `RankUp` key in Breakout's
src/shared/Sounds.luau (Feedback rankUp: your bay's rank flag rises in the new colour, "PROMOTED"). Built from the goo
lab's own world (tools/goo_lab_music.py): rising goo bubbles and a theremin glide, then LAB's "discovery" arpeggio with
its mad-science lydian F# (G C E F# G) on clarinet and glockenspiel landing on a C major brass hit with an oom-pah tuba.
Not shared with any other game. Starts on its first sample; stereo 44.1 kHz .ogg (+ preview wav) in
listening/breakout-lab/sfx/ as BreakoutRankUp.
Usage: python tools/breakout_rankup_sfx.py [out folder]
"""
import json
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cozy_music as C  # noqa: E402
from build_a_pet_audio import finish_shot, loudness  # noqa: E402
from goo_lab_music import blorp, bubbles, theremin  # noqa: E402

from mouthmixer.arrange.render import write_audio  # noqa: E402

SR = C.SR
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "listening" / "breakout-lab" / "sfx"


def chord(t, l, ps, v):
    return [(t, l, p, v) for p in ps]


def sounds():
    arp = [(.12 + k * .08, .12, p, 96 + 4 * k) for k, p in enumerate((67, 72, 76, 78, 79))]
    return {"RankUp": (1.7, -4.0, [
        (blorp, [(0, .25, 48, 110)], -6), (bubbles, [(0, .6, 60, 100)], -8),
        (theremin, [(.02, .45, 72, 96), (.25, .3, 84, 100)], -8),
        ("sfz:clarinet", arp, -3), ("sfz:glockenspiel", [(t, .1, p + 12, v) for t, l, p, v in arp], -9),
        ("gm:brass_section", chord(.55, .9, (60, 64, 67, 72), 116), -4),
        ("gm:tuba", [(.55, .3, 36, 116), (.9, .25, 43, 100), (1.15, .45, 36, 108)], -6),
        ("sfz:glockenspiel", chord(.55, .9, (84, 88, 91), 104), -9),
        ("kit:cozy", [(.55, .2, 36, 120), (.55, .2, 38, 116), (.55, 1.0, 49, 112)], -7),
        (bubbles, [(.6, .8, 72, 80)], -14)],
        "Promoted! Goo bubbles and a theremin glide up, the lab's discovery arpeggio G-C-E-F#-G (the mad-science F#) on "
        "clarinet and glockenspiel, then a C major brass hit with an oom-pah tuba and a crash.")}


def save(y, name):
    y = np.asarray(y, np.float32)
    (OUT / "preview").mkdir(parents=True, exist_ok=True)
    for final in (OUT / f"{name}.ogg", OUT / "preview" / f"{name}.wav"):
        tmp = final.with_name(f".{final.stem}.tmp{final.suffix}")
        write_audio(y, tmp)
        os.replace(tmp, final)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for key, (secs, peak, parts, desc) in sounds().items():
        y = finish_shot(C.render(parts, 60, secs, False, -16), secs, peak, mono=False, fade=0.3)
        save(y, "Breakout" + key)
        _, pk, _ = C.check(y, False)
        rows.append({"name": "Breakout" + key, "slot": key, "game": "Breakout", "seconds": round(y.shape[1] / SR, 3),
                     "loop": False, "lufs": round(float(loudness(y)), 1), "peak_db": pk, "desc": desc})
        print(rows[-1])
    (OUT / "info.json").write_text(json.dumps(rows, indent=1))
