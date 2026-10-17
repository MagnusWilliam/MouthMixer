"""Cleaning a transcription against its own stem.

Basic Pitch breaks a held organ, violin or piano note into a spray of short ones, ends notes before the sound does,
and now and then lands a semitone off (the user: "chopping them up into smaller notes and spamming them", "not
holding the notes long enough", "tune errors"). Each fix below is checked against the stem's constant-Q
spectrum, so it follows what is actually sounding:

- `merge`: fragments of one pitch with a small gap between them become one note;
- `hold`: a note lasts as long as its pitch keeps sounding in the stem (until it fades 15 dB or the pitch is struck
  again);
- `retune`: a note moves a semitone when that neighbour is clearly stronger over the note's span;
- `snap`: a note's start moves to the stem's nearest attack (within 40 ms).
"""

from __future__ import annotations

import numpy as np

SR = 44100
HOP = 512
LO = 24  # the constant-Q spectrum starts at C1


def cqt_db(x: np.ndarray) -> np.ndarray:
    """|CQT| in dB, one bin per semitone from C1 (MIDI 24) up 84 semitones; frames every HOP samples."""
    import librosa

    C = np.abs(librosa.cqt(x, sr=SR, hop_length=HOP, fmin=librosa.midi_to_hz(LO), n_bins=84, bins_per_octave=12))
    return librosa.amplitude_to_db(C, ref=np.max)


def _fr(t: float) -> int:
    return int(round(t * SR / HOP))


def merge(notes: list[dict], gap: float = 0.12) -> list[dict]:
    """Same-pitch fragments closer than `gap` seconds join into one note."""
    out = []
    by_pitch: dict[int, list[dict]] = {}
    for n in sorted(notes, key=lambda n: n["t"]):
        by_pitch.setdefault(n["pitch"], []).append(dict(n))
    for p, ns in by_pitch.items():
        cur = ns[0]
        for n in ns[1:]:
            if n["t"] - (cur["t"] + cur["dur"]) <= gap:
                cur["dur"] = max(cur["dur"], n["t"] + n["dur"] - cur["t"])
                cur["amp"] = max(cur.get("amp", 0), n.get("amp", 0))
            else:
                out.append(cur)
                cur = n
        out.append(cur)
    return sorted(out, key=lambda n: (n["t"], n["pitch"]))


def hold(notes: list[dict], C: np.ndarray, drop_db: float = 15.0, max_s: float = 4.0) -> list[dict]:
    """Each note lasts while its pitch keeps sounding: until the bin falls `drop_db` under the note's peak, or the
    same pitch starts again."""
    starts: dict[int, list[float]] = {}
    for n in notes:
        starts.setdefault(n["pitch"], []).append(n["t"])
    for v in starts.values():
        v.sort()
    out = []
    for n in notes:
        b = n["pitch"] - LO
        if not 0 <= b < C.shape[0]:
            out.append(n)
            continue
        a = _fr(n["t"])
        end = _fr(n["t"] + n["dur"])
        pk = C[b, a:max(end, a + 1)].max()
        nxt = next((t for t in starts[n["pitch"]] if t > n["t"] + 0.02), None)
        limit = min(C.shape[1] - 1, _fr(n["t"] + max_s), _fr(nxt) if nxt is not None else C.shape[1] - 1)
        f = end
        while f < limit and C[b, f] > pk - drop_db:
            f += 1
        m = dict(n)
        m["dur"] = round(max(n["dur"], (f - a) * HOP / SR), 4)
        out.append(m)
    return out


def retune(notes: list[dict], C: np.ndarray, ratio_db: float = 3.0) -> list[dict]:
    """A note moves a semitone when the neighbouring bin is `ratio_db` stronger on average over its span."""
    out = []
    for n in notes:
        b = n["pitch"] - LO
        a, e = _fr(n["t"]), max(_fr(n["t"] + n["dur"]), _fr(n["t"]) + 1)
        if not 1 <= b < C.shape[0] - 1:
            out.append(n)
            continue
        here = C[b, a:e].mean()
        down, up = C[b - 1, a:e].mean(), C[b + 1, a:e].mean()
        m = dict(n)
        if max(down, up) > here + ratio_db:
            m["pitch"] = n["pitch"] + (1 if up > down else -1)
        out.append(m)
    return out


def in_key(notes: list[dict], C: np.ndarray, scale_pcs: set[int], chord_pcs_at, strong_db: float = -10.0) -> list[dict]:
    """Drop a note whose pitch class is in neither the song's scale nor the chord sounding then, unless the stem
    sounds it strongly (within `strong_db` of the loudest pitch in those frames): those are bleed from other parts,
    which the transcriber hears as off-key notes. `chord_pcs_at(seconds)` -> set of pitch classes."""
    out = []
    for n in notes:
        pc = n["pitch"] % 12
        if pc in scale_pcs or pc in chord_pcs_at(n["t"] + min(0.05, n["dur"] / 2)):
            out.append(n)
            continue
        b = n["pitch"] - LO
        a, e = _fr(n["t"]), max(_fr(n["t"] + n["dur"]), _fr(n["t"]) + 1)
        if 0 <= b < C.shape[0] and (C[b, a:e] - C[:, a:e].max(axis=0)).mean() > strong_db:
            out.append(n)
    return out


def gate(notes: list[dict], x: np.ndarray, floor_db: float = -30.0) -> list[dict]:
    """Keep only notes where their own stem is playing: the stem's level over the note within `floor_db` of the
    stem's loudest second. (The transcriber finds 'notes' in near-silence: a stem 60 dB down still gave hundreds.)"""
    w = int(SR)
    n_ = len(x) // w * w
    loud = np.sqrt(np.mean(x[:n_].reshape(-1, w) ** 2, axis=1)).max() if n_ else 1.0
    out = []
    for n in notes:
        a, b = int(n["t"] * SR), int((n["t"] + max(n["dur"], 0.05)) * SR)
        lv = float(np.sqrt(np.mean(x[a:b] ** 2))) if b > a else 0.0
        if 20 * np.log10(lv / (loud + 1e-12) + 1e-12) > floor_db:
            out.append(n)
    return out


def strum(notes: list[dict], beat_of=None, spread: float = 0.011, together: float = 0.04) -> list[dict]:
    """Chords played like a guitar, not a piano: notes starting within `together` seconds are one strum; the
    pick crosses the strings `spread` seconds apart, low to high on a downstroke (on the beat and the 8ths),
    high to low on an upstroke (the 16ths between), the first string loudest. `beat_of(seconds)` -> beats."""
    notes = sorted(notes, key=lambda n: n["t"])
    out, i = [], 0
    while i < len(notes):
        grp = [notes[i]]
        while i + len(grp) < len(notes) and notes[i + len(grp)]["t"] - notes[i]["t"] <= together:
            grp.append(notes[i + len(grp)])
        i += len(grp)
        t0 = min(n["t"] for n in grp)
        up = False
        if beat_of is not None:
            pos = beat_of(t0) * 4
            up = int(round(pos)) % 2 == 1  # an off 16th: the hand is coming back up
        order = sorted(grp, key=lambda n: n["pitch"], reverse=up)
        # one strum rings and stops as one: every string ends together, at the group's median end (notes that
        # each kept their own transcribed length sounded like several strums layered, cut off one by one)
        end = t0 + float(np.median([n["t"] + n["dur"] - t0 for n in grp]))
        for k, n in enumerate(order):
            m = dict(n)
            m["t"] = round(t0 + k * spread, 4)
            m["dur"] = round(max(0.05, end - m["t"]), 4)
            m["amp"] = n.get("amp", 0.5) * (1.0 - 0.06 * k)
            out.append(m)
    return out


def snap(notes: list[dict], x: np.ndarray, window: float = 0.04) -> list[dict]:
    """Note starts move to the stem's nearest attack within `window` seconds."""
    import librosa

    on = librosa.onset.onset_detect(y=x, sr=SR, hop_length=256, units="time", backtrack=True)
    out = []
    for n in notes:
        m = dict(n)
        if len(on):
            i = int(np.argmin(np.abs(on - n["t"])))
            if abs(on[i] - n["t"]) <= window:
                m["dur"] = round(n["dur"] + (n["t"] - on[i]), 4)
                m["t"] = round(float(on[i]), 4)
        out.append(m)
    return out


def roll_f(notes: list[dict], C: np.ndarray, thresh_db: float = -30.0) -> tuple[float, float, float]:
    """Frame-level agreement of the notes with the stem: precision (our sounding notes that the stem has), recall
    (the stem's strong pitches that we sound), F. The stem's 'sounding' pitches are local peaks within 30 dB of the
    frame's loudest."""
    T = C.shape[1]
    mine = np.zeros_like(C, dtype=bool)
    for n in notes:
        b = n["pitch"] - LO
        if 0 <= b < C.shape[0]:
            mine[b, _fr(n["t"]):min(T, _fr(n["t"] + n["dur"]) + 1)] = True
    peak = (C > np.r_[C[:1] - 1, C[:-1]]) & (C >= np.r_[C[1:], C[-1:] - 1])
    ref = peak & (C > C.max(axis=0, keepdims=True) + thresh_db) & (C.max(axis=0, keepdims=True) > -50)
    tp = (mine & ref).sum()
    p = tp / max(1, mine.sum())
    r = tp / max(1, ref.sum())
    return round(float(p), 3), round(float(r), 3), round(float(2 * p * r / (p + r + 1e-9)), 3)


def skyline(notes: list[dict], split: int = 66, together: float = 0.04) -> tuple[list[dict], list[dict]]:
    """(melody, back): the melody is the top note of each attack from `split` up; everything under it is the back
    part. (A fixed pitch split let low melody notes into the back part: "a jumbled pile of notes".)"""
    groups: dict[int, list[dict]] = {}
    for n in notes:
        groups.setdefault(round(n["t"] / together), []).append(n)
    mel, back = [], []
    for g in groups.values():
        top = max(g, key=lambda n: n["pitch"])
        for n in g:
            (mel if n is top and n["pitch"] >= split else back).append(n)
    return sorted(mel, key=lambda n: n["t"]), sorted(back, key=lambda n: n["t"])


def clean_back(back: list[dict], mel: list[dict], short: float = 0.35, under: int = 5,
               together: float = 0.04) -> list[dict]:
    """While a melody note sounds, a back-part note that is alone and short, or sits within `under` semitones below
    the melody note, is the melody's own spill (grace notes, doublings): dropped, so both parts stay smooth."""
    starts: dict[int, int] = {}
    for n in back:
        starts[round(n["t"] / together)] = starts.get(round(n["t"] / together), 0) + 1
    out = []
    for n in back:
        m = next((m for m in mel if m["t"] <= n["t"] + 0.01 < m["t"] + m["dur"]), None)
        alone = starts[round(n["t"] / together)] < 2
        if m is not None and ((alone and n["dur"] < short) or 0 < m["pitch"] - n["pitch"] < under):
            continue
        out.append(n)
    return out


def ringing(C: np.ndarray, t: float, lo: int = 45, hi: int = 80, within_db: float = 12.0) -> int:
    """How many pitches ring 30-150 ms after an attack at `t` (local peaks within `within_db` of the loudest): 3+ is
    a strum, 1-2 a picked note or a quick chop. The stem's own answer, not the transcriber's (it misses strings)."""
    s = C[lo - LO:hi - LO, _fr(t + 0.03):max(_fr(t + 0.15), _fr(t + 0.03) + 1)].mean(axis=1)
    pk = (s > np.r_[s[:1] - 1, s[:-1]]) & (s >= np.r_[s[1:], s[-1:] - 1]) & (s > s.max() - within_db)
    return int(pk.sum())
