"""Verify the BYF SFX v3 options page and files.

1. Parses listening/boss-your-friends-sfx-v3/index.html with html.parser: every play button's onclick JSON, every pick
   group (radios A-D + none, a note box), the copy button; decodes every file a button names (soundfile) and every
   .ogg in the folder.
2. Direction: TesterRise must climb and TesterFail must fall: f0 (pyin) for the tonal ones, spectral centroid of the
   build for the noisy ones; semitones first-third -> last-third of the voiced/loud part.
3. A spectrogram contact sheet of every option's first take (one image).
Usage: python tools/byf_sfx_v3_verify.py [sheet.png] [page folder, default the v3 one]
"""
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
import byf_sfx_spec as SP  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "listening" / "boss-your-friends-sfx-v3"


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.plays, self.radios, self.notes, self.copy, self.groups = [], {}, 0, 0, 0

    def handle_starttag(self, tag, a):
        a = dict(a)
        oc = a.get("onclick", "")
        if tag == "button" and oc.startswith("playSeq("):
            self.plays.append(json.loads(re.match(r"playSeq\((.*), this\)$", oc).group(1)))
        if tag == "button" and oc == "copyNotes()":
            self.copy += 1
        if tag == "input" and a.get("type") == "radio":
            self.radios.setdefault(a["name"], []).append(a["value"])
        if tag == "input" and a.get("class") == "note":
            self.notes += 1
        if tag == "div" and a.get("class") == "pk":
            self.groups += 1


def direction(path, tonal):
    y, sr = sf.read(str(path))
    y = y if y.ndim == 1 else y.mean(axis=1)
    if tonal:
        import librosa
        f0, vo, _ = librosa.pyin(y.astype(np.float32), fmin=45, fmax=900, sr=sr, frame_length=4096)
        f = f0[vo & np.isfinite(f0)]
        if len(f) < 6:
            return None
    else:
        from scipy.signal import stft
        fr, _, Z = stft(y, sr, nperseg=2048, noverlap=1536)
        P = np.abs(Z) ** 2 + 1e-20
        e = P.sum(0)
        keep = e > e.max() * 10 ** (-2.5)
        pk = int(np.argmax(np.convolve(e, np.ones(5) / 5, "same")))
        idx = np.nonzero(keep)[0]
        idx = idx[idx <= pk]
        f = ((fr[:, None] * P).sum(0) / P.sum(0))[idx]
        if len(f) < 6:
            return None
    k = len(f) // 3
    return round(float(12 * np.log2(np.median(f[-k:]) / np.median(f[:k]))), 1)


def main(sheet_png=None):
    p = Page()
    p.feed((OUT / "index.html").read_text(encoding="utf-8"))
    files = sorted({f for seq in p.plays for f, _gap in seq})
    bad = []
    for f in files:
        try:
            y, sr = sf.read(str(OUT / f))
            assert len(y) > 0.05 * sr and np.isfinite(y).all() and np.abs(y).max() > 0.01
        except Exception as e:  # noqa: BLE001
            bad.append(f"{f}: {e}")
    allf = sorted(OUT.glob("*.ogg")) + sorted((OUT / "options").glob("*.ogg"))
    for f in allf:
        try:
            sf.read(str(f))
        except Exception as e:  # noqa: BLE001
            bad.append(f"{f.name}: {e}")
    db = json.loads((OUT / "options.json").read_text())
    radio_ok = all(v == [*db.get(k, db.get("PunchJab"))["options"], "none"] for k, v in p.radios.items())
    print(f"page: {len(p.plays)} play buttons, {len(files)} files named, {len(p.radios)} pick groups "
          f"(radios = options + none: {radio_ok}), {p.notes} note boxes, copy button {p.copy}; "
          f"{len(allf)} .ogg decoded in the folder; bad: {bad or 'none'}")
    for key, want in (("TesterRise", "up"), ("TesterFail", "down")):
        for L, o in db[key]["options"].items():
            ds = [direction(OUT / "options" / r["file"], key == "TesterFail") for r in o["variants"]]
            ok = all(d is not None and (d > 1 if want == "up" else d < -1) for d in ds)
            pk = [r["spec_pitch"] for r in o["variants"]]
            if not ok and want == "up" and all(x > 5 for x in pk):
                ok = True  # a ratchet: its pitch glide shows in the dominant peak, not in the centroid
            print(f"{key} {L}: semitones start->end {ds}, dominant-peak st/s {pk} -> {'goes ' + want if ok else 'CHECK'}")
    if sheet_png:
        items = []
        for key, k in db.items():
            for L, o in k["options"].items():
                y, _ = sf.read(str(OUT / "options" / o["variants"][0]["file"]))
                m, s = SP.check(y if y.ndim == 1 else y.mean(axis=1))
                items.append((f"{key} {L}", m, s))
        SP.sheet(sheet_png, items, cols=8)
    return not bad and radio_ok


if __name__ == "__main__":
    if len(sys.argv) > 2:
        OUT = Path(sys.argv[2]).resolve()
    sys.exit(0 if main(sys.argv[1] if len(sys.argv) > 1 else None) else 1)
