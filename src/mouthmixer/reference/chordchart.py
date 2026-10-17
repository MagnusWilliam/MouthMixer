"""A chord chart from a song's clean stems: the bass's root under each half bar and the harmony instruments' notes
over it (a piano transcription, plus any other parts' notes), matched against chord templates.

Accompaniment rebuilt from a chart (voiced the way its instrument plays, on the stem's rhythm) is in key by
construction; transcribing every accompaniment note from an imperfect stem carried each wrong or missed note
into the remake (the user: strings "don't match the key at all", guitar "stuttering").
"""

from __future__ import annotations

from collections import Counter

import numpy as np

NAMES = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]
QUALITIES = {"maj7": [0, 4, 7, 11], "7": [0, 4, 7, 10], "m7": [0, 3, 7, 10], "": [0, 4, 7], "m": [0, 3, 7],
             "sus4": [0, 5, 7], "7sus4": [0, 5, 7, 10], "m7b5": [0, 3, 6, 10], "6": [0, 4, 7, 9], "m9": [0, 3, 7, 10, 14],
             "maj9": [0, 4, 7, 11, 14], "9": [0, 4, 7, 10, 14]}


def name_chord(root: int, weights: dict[int, float]) -> str:
    """The chord quality over `root` that best explains the pitch-class weights (extra tones cost, missing ones
    cost less: a voicing often leaves out the fifth)."""
    tot = sum(weights.values()) or 1.0
    w = {pc: v / tot for pc, v in weights.items()}
    best, score = "", -9.0
    for q, iv in QUALITIES.items():
        tones = {(root + i) % 12 for i in iv}
        s = sum(v for pc, v in w.items() if pc in tones) - 0.9 * sum(v for pc, v in w.items() if pc not in tones)
        s -= 0.04 * sum(1 for t in tones if w.get(t, 0) < 0.03 and t != (root + 7) % 12)  # missing tones (not the fifth)
        s -= 0.01 * len(iv)  # the simpler chord when it explains the notes as well
        if s > score:
            best, score = q, s
    return NAMES[root] + best


def chart(bass_notes: list[dict], harmony_notes: list[dict], beat_of, n_bars: int, per_bar: int = 2) -> list[dict]:
    """[{bar, half, beat, name, root, pcs}] for each 1/`per_bar` of a bar. `beat_of(seconds)` -> beats from the
    first downbeat. Bass notes give the root (the longest sounding), harmony notes the colour (weighted by how
    long they sound in the slot)."""
    span = 4.0 / per_bar
    out = []
    for bar in range(n_bars):
        for h in range(per_bar):
            b0, b1 = bar * 4 + h * span, bar * 4 + (h + 1) * span
            rw: Counter = Counter()
            for n in bass_notes:
                s, e = beat_of(n["t"]), beat_of(n["t"] + n["dur"])
                ov = min(b1, e) - max(b0 - 0.25, s)
                if ov > 0:
                    rw[n["pitch"] % 12] += ov
            pw: Counter = Counter()
            for n in harmony_notes:
                s, e = beat_of(n["t"]), beat_of(n["t"] + n["dur"])
                ov = min(b1, e) - max(b0, s)
                if ov > 0:
                    pw[n["pitch"] % 12] += ov * (0.5 + n.get("amp", 0.5))
            if not rw and not pw:
                out.append({"bar": bar, "half": h, "beat": b0, "name": "-", "root": None, "pcs": []})
                continue
            root = rw.most_common(1)[0][0] if rw else max(pw, key=pw.get)
            for pc, v in rw.items():
                pw[pc] += 0.5 * v  # the bass is part of the harmony too
            name = name_chord(root, dict(pw))
            q = name[len(NAMES[root]):]
            out.append({"bar": bar, "half": h, "beat": b0, "name": name, "root": root,
                        "pcs": sorted({(root + i) % 12 for i in QUALITIES[q]})})
    return out


def at(ch: list[dict], beat: float) -> dict:
    """The chart slot sounding at `beat`."""
    best = ch[0]
    for c in ch:
        if c["beat"] <= beat + 1e-6:
            best = c
        else:
            break
    return best


def sounding(C: np.ndarray, f0: int, f1: int, pcs, lo: int, hi: int, k: int, within_db: float = 12.0,
             lo_midi: int = 24) -> list[int]:
    """Up to `k` pitches between `lo` and `hi` that a stem's constant-Q spectrum `C` (dB, one bin per semitone from
    `lo_midi`) sounds over frames f0..f1, chosen only among the chord's pitch classes `pcs`: loudest
    first, within `within_db` of the loudest, no two a semitone apart, no quieter octave/twelfth above a pick (its
    overtone). In key by construction, in the register and voicing the part plays."""
    if f1 <= f0 or not pcs:
        return []
    prof = C[:, f0:f1].mean(axis=1)
    cand = []
    for m in range(max(lo, lo_midi + 1), min(hi, lo_midi + C.shape[0] - 2) + 1):
        b = m - lo_midi
        if m % 12 in pcs:
            cand.append((float(prof[b]), m))
    if not cand:
        return []
    cand.sort(reverse=True)
    top, out, picked = cand[0][0], [], []
    for v, m in cand:  # loudest first; a neighbour of a pick is the same note's vibrato or bleed, not a voice
        if len(out) < k and v > top - within_db and all(abs(m - o) > 1 for o in out) and                 not any(m - o in (12, 19, 24) and v < lvl - 6 for o, lvl in zip(out, picked)):  # an overtone of a pick
            out.append(m)
            picked.append(v)
    return sorted(out)
