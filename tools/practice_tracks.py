"""Practice tracks for recording parts with your mouth (beatbox, hum) against a song kit, with any recorder.
Every track starts the same way so a recording lines up by itself: bar 1, four clicks to listen to; bar 2, four
clicks to say "ta" on; then the music. Writes listening/kits/<slug>/record/:
  00_calibrate_drums.ogg  your own sounds, 12 of each: kick (low clicks), snare (middle), hi-hat (high), open hat
                          (highest), a silent bar between them
  01_drums_<section>.ogg  the melody and the chords of an 8-bar stretch of that section, played 4 times round, with a
                          soft click on every beat; do the part each time round (the best round is picked)
  layout.json             where everything sits in each track, for tools/mouth_to_midi.py
Usage: python tools/practice_tracks.py safety-off
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_kit import KITS, SONGS  # noqa: E402

from mouthmixer.arrange import instruments as I  # noqa: E402
from mouthmixer.arrange import styles  # noqa: E402,F401
from mouthmixer.arrange.render import write_audio  # noqa: E402
from mouthmixer.studio import refkit as K  # noqa: E402

SR = 44100
ROOT = Path(__file__).resolve().parents[1]
TONES = {"min9": [0, 3, 7, 10, 14], "min7": [0, 3, 7, 10], "maj7": [0, 4, 7, 11], "maj9": [0, 4, 7, 11, 14],
         "dom7": [0, 4, 7, 10], "dom7sus4": [0, 5, 7, 10], "dom9": [0, 4, 7, 10, 14], "min": [0, 3, 7], "maj": [0, 4, 7]}
# which 8 bars of each section to practise over (bar numbers from 1, as in FL)
PRACTICE = {"safety-off": {"verse": 9, "chorus": 25}}
ROUNDS, LOOP_BARS, COUNT_IN = 4, 8, 2
LEAD_S = 1.0  # silence before the first click (some players clip a file's first instant)


def click(freq, gain, n=0.03):
    t = np.arange(int(n * SR)) / SR
    return gain * np.sin(2 * np.pi * freq * t) * np.exp(-t * 110)


def put(buf, t, x):
    i = int(round(t * SR))
    if 0 <= i < buf.shape[1]:
        m = min(len(x), buf.shape[1] - i)
        buf[:, i:i + m] += x[:m]


def lead_in(buf):
    return np.concatenate([np.zeros((2, int(LEAD_S * SR)), np.float32), buf], axis=1)


def count_in(buf, beat):
    for k in range(4):  # bar 1: listen
        put(buf, k * beat, click(1500 if k == 0 else 1000, 0.5))
    for k in range(4):  # bar 2: say "ta" on these
        put(buf, (4 + k) * beat, click(1800 if k == 0 else 1200, 0.6))


def voiced(chords, a_beat, b_beat, shift_s, beat):
    """Held block chords (two a bar) around middle C, soft."""
    out = []
    for c in chords:
        if a_beat <= c["start"] < b_beat:
            root = 55 + (c["root"] - 7) % 12  # G3 .. F#4
            for iv in TONES.get(c["quality"], [0, 4, 7])[:4]:
                p = root + iv
                p -= 12 if p > 72 else 0
                out.append(((c["start"] - a_beat) * beat + shift_s, c["length"] * beat - 0.03, p, 52))
    return out


def main(slug):
    kit = KITS[slug]
    S = json.load(open(SONGS / kit["song"] / "song.json", encoding="utf-8"))
    v = S["versions"][kit["version"]]
    beat = 60 / v["bpm"]
    bar = 4 * beat
    OUT = ROOT / "listening/kits" / slug / "record"
    OUT.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(0)
    layout = {"bpm": v["bpm"], "beat_s": beat, "lead_s": LEAD_S, "count_in_bars": COUNT_IN, "ta_bar": 2, "tracks": {}}
    # ---- calibration: blocks of 12 hits per sound, a silent bar between
    blocks = [("kick", 600), ("snare", 1000), ("hat", 1600), ("open_hat", 2200)]
    total = (COUNT_IN + len(blocks) * 4) * bar + 2
    buf = np.zeros((2, int(total * SR)), np.float32)
    count_in(buf, beat)
    cal = []
    at = COUNT_IN
    for name, f in blocks:
        for k in range(12):
            put(buf, (at * 4 + k) * beat, click(f, 0.45, 0.05))
        cal.append({"sound": name, "from_bar": at + 1, "bars": 3})
        at += 4  # 3 bars of hits, 1 silent
    write_audio(lead_in(buf), OUT / "00_calibrate_drums.ogg")
    layout["tracks"]["00_calibrate_drums"] = {"kind": "calibrate", "blocks": cal}
    # ---- one practice track per section: melody + chords, 4 rounds of 8 bars, soft clicks
    lead = next(t for t in v["tracks"] if t["name"].startswith("Lead"))
    lead_key = K.register(lead["key"])
    for i, (sec, first_bar) in enumerate(PRACTICE[slug].items(), start=1):
        a, b = (first_bar - 1) * 4, (first_bar - 1 + LOOP_BARS) * 4
        total = (COUNT_IN + ROUNDS * LOOP_BARS) * bar + 3
        mel, ch = [], []
        for r in range(ROUNDS):
            shift = (COUNT_IN + r * LOOP_BARS) * bar
            mel += [((s - a) * beat + shift, l * beat, p, vel) for s, l, p, vel in lead["notes"] if a <= s < b]
            ch += voiced(v["chords"], a, b, shift, beat)
        y = I.render(lead_key, mel, total, rng) * 0.9 + I.render(K.register("sfz:piano@cyn"), ch, total, rng) * 0.55
        y = y / (np.abs(y).max() + 1e-9) * 0.7
        buf = np.zeros_like(y, dtype=np.float32)
        buf[:, : y.shape[1]] = y
        count_in(buf, beat)
        for k in range(ROUNDS * LOOP_BARS * 4):  # a soft click on every beat, a little brighter on each bar's 1
            put(buf, (COUNT_IN * 4 + k) * beat, click(1400 if k % 4 == 0 else 1000, 0.12 if k % 4 == 0 else 0.07))
        name = f"{i:02d}_drums_{sec}"
        write_audio(lead_in(buf), OUT / f"{name}.ogg")
        layout["tracks"][name] = {"kind": "drums", "section": sec, "song_bar": first_bar, "loop_bars": LOOP_BARS,
                                  "rounds": ROUNDS}
        print(name, f"{total:.0f} s", len(mel), "melody notes", flush=True)
    (OUT / "layout.json").write_text(json.dumps(layout, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
