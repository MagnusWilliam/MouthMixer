"""Matched drum kits from the dissected references: for each song, its real kick, snare and hi-hat (MDX23C DrumSep
pieces) against every drum sound in the Blocks studio, the closest of each picked by tone (third-octave band shape of
a typical loud hit, level-free). Toms take the kick's kit, open hat / ride / crash the hat's, rim / clap / stick the
snare's. Writes ~/MouthMixer/blocks/persona_kits.json: {slug: {"title", "map": {note: source kit}, "match_db": {...}}}.
Usage: python tools/persona_kits.py
"""
import json
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf

from mouthmixer import config
from mouthmixer.app import blocks as B
from mouthmixer.arrange import tone

SR = 22050
AN = config.home() / "analysis"
PIECES = {"kick": 36, "snare": 38, "hh": 42}
FOLLOW = {36: [50, 48, 47, 45, 43, 41], 38: [40, 39, 37], 42: [46, 51, 49, 44]}


def typical_hit(path, win=0.15):
    """The band shape of a piece's loud hits (median over up to 40 of them)."""
    y, _ = librosa.load(str(path), sr=SR, mono=True)
    on = librosa.onset.onset_detect(y=y, sr=SR, units="samples", hop_length=256, backtrack=True)
    if not len(on):
        return None
    lv = np.array([np.sqrt(np.mean(y[i:i + 2048] ** 2)) for i in on])
    keep = on[lv > np.percentile(lv, 75)][:40]
    if len(keep) < 4:
        return None
    shapes = [tone.bands(y[i:i + int(win * SR)]) for i in keep if i + int(win * SR) < len(y)]
    return np.median(np.array(shapes), axis=0) if shapes else None


def kit_shape(kit, note):
    y, sr = sf.read(B.render_sample(kit, note, 110))
    m = y.mean(axis=1) if y.ndim > 1 else y
    m = librosa.resample(m, orig_sr=sr, target_sr=SR)
    return tone.bands(m[: int(0.15 * SR)])


def main():
    # the 8-bit kit's noise-burst snare looks like a bright snare on paper but no reference uses one: not a candidate
    cand = {n: {k: kit_shape(k, n) for k in B.KITS if k != "kit:chip" and not k.startswith("pkit:")} for n in PIECES.values()}
    out = {}
    for d in sorted(AN.glob("*")):
        files = {p.stem.split("_(")[1].split(")")[0].lower(): p for p in (d / "drumsep").glob("*.wav")} if (d / "drumsep").exists() else {}
        if not all(k in files for k in PIECES):
            continue
        pick, err = {}, {}
        for piece, note in PIECES.items():
            ref = typical_hit(files[piece])
            if ref is None:
                break
            ok = ref > -40  # the bands the real hit actually has
            dist = {k: float(np.sqrt(np.mean((np.maximum(s, -60) - ref)[ok] ** 2))) for k, s in cand[note].items()}
            best = min(dist, key=dist.get)
            pick[note], err[piece] = best, round(dist[best], 1)
        if len(pick) < 3:
            print("skip (too few drums):", d.name)
            continue
        m = {str(n): k for n, k in pick.items()}
        for src, notes in FOLLOW.items():
            for n in notes:
                m[str(n)] = pick[src]
        title = d.name.replace("-", " ").title()
        out[d.name] = {"title": title, "map": m, "match_db": err, "rough": max(err.values()) > 9}
        print(f"{title:42s} kick {pick[36]:12s} snare {pick[38]:12s} hat {pick[42]:12s} (dB apart: {err})", flush=True)
    p = B.root() / "persona_kits.json"
    p.write_text(json.dumps(out, indent=1))
    print(len(out), "kits ->", p)


if __name__ == "__main__":
    main()
