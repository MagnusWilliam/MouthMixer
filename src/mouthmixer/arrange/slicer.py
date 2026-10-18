"""Cutting scale recordings into one-note samples (the University of Iowa instrument samples come as chromatic
scales, one file per string and dynamic: Violin.arco.mf.sulD.D4B4.stereo.aif).

A note is a stretch above a level floor between silences; its pitch is pYIN's median over its middle, checked
against the next expected step of the scale. Notes are written as <name>_<Note><octave>_v<layer>.wav for
`instruments.folder_sfz`.
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np

SR = 44100
NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
FLAT = {"Db": 1, "Eb": 3, "Gb": 6, "Ab": 8, "Bb": 10}


def midi_of(name: str) -> int:
    """'Bb4' / 'C#5' / 'G3' -> MIDI (C4 = 60)."""
    m = re.fullmatch(r"([A-G])([b#]?)(-?\d)", name)
    if not m:
        raise ValueError(name)
    pc = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[m[1]] + {"b": -1, "#": 1, "": 0}[m[2]]
    return 12 * (int(m[3]) + 1) + pc


def note_name(midi: int) -> str:
    return f"{NAMES[midi % 12]}{midi // 12 - 1}"


def segments(x: np.ndarray, floor_db: float = -40.0, min_len: float = 0.25, gap: float = 0.08) -> list[tuple[int, int]]:
    """(start, end) samples of the sounding stretches of a mono signal: above `floor_db` under its loudest 20 ms,
    gaps shorter than `gap` s bridged, stretches shorter than `min_len` s dropped."""
    w = int(0.02 * SR)
    n = len(x) // w
    e = 20 * np.log10(np.sqrt(np.mean(x[: n * w].reshape(n, w) ** 2, axis=1)) + 1e-9)
    on = e > e.max() + floor_db
    out, i = [], 0
    while i < n:
        if not on[i]:
            i += 1
            continue
        j = i
        while j < n and (on[j] or (j + int(gap / 0.02) < n and on[j:j + int(gap / 0.02)].any())):
            j += 1
        if (j - i) * 0.02 >= min_len:
            out.append((i * w, j * w))
        i = j
    return out


def pitch_of(x: np.ndarray, lo: int, hi: int) -> float | None:
    """Median pYIN pitch (MIDI, fractional) over the middle half of a note, or None if unvoiced."""
    import librosa

    m = x[len(x) // 4: 3 * len(x) // 4]
    f0, vo, _ = librosa.pyin(m, fmin=librosa.midi_to_hz(lo - 3), fmax=librosa.midi_to_hz(max(hi + 3, lo + 12)), sr=SR,
                             hop_length=512)  # at least an octave wide (pYIN needs room for its pitch states)
    f = f0[vo] if vo is not None else []
    return float(np.median(librosa.hz_to_midi(f))) if len(f) else None


def slice_scale(path: Path, lo: int, hi: int, floor_db: float = -40.0, in_tune: bool = True) -> list[tuple[int, np.ndarray]]:
    """[(midi, stereo samples)] for each note found in a chromatic scale recording from `lo` to `hi`; a note is
    kept only when its measured pitch is within 0.5 semitone of a scale step not yet taken, and (`in_tune`) moved
    onto that step exactly."""
    import soundfile as sf

    y, sr = sf.read(str(path), always_2d=True)
    if sr != SR:
        import librosa

        y = librosa.resample(y.T, orig_sr=sr, target_sr=SR).T
    y = y.T.astype(np.float32)
    mono = y.mean(axis=0)
    out, taken = [], set()
    for a, b in segments(mono, floor_db):
        p = pitch_of(mono[a:b], lo, hi)
        if p is None:
            continue
        k = int(round(p))
        if lo <= k <= hi and abs(p - k) < 0.5 and k not in taken:
            taken.add(k)
            a0 = max(0, a - int(0.01 * SR))
            seg = y[:, a0:b + int(0.15 * SR)].copy()
            if in_tune and abs(p - k) > 0.03:  # players drift: resample the note onto its exact pitch
                from scipy.signal import resample

                seg = resample(seg, int(round(seg.shape[1] * 2 ** ((p - k) / 12))), axis=1).astype(np.float32)
            f = min(int(0.1 * SR), seg.shape[1])
            seg[:, -f:] *= np.linspace(1, 0, f)
            out.append((k, seg))
    return out


def trim_note(path: Path, midi: int, floor_db: float = -45.0, in_tune: bool = True) -> np.ndarray | None:
    """One recorded note (a library that ships a file per note, e.g. Iowa's 2012+ sets): the loudest sounding stretch,
    with its lead-in and a short tail, tuned onto `midi` exactly. None if the pitch read is over half a semitone off."""
    import soundfile as sf

    y, sr = sf.read(str(path), always_2d=True)
    if sr != SR:
        import librosa

        y = librosa.resample(y.T, orig_sr=sr, target_sr=SR).T
    y = y.T.astype(np.float32)
    mono = y.mean(axis=0)
    segs = segments(mono, floor_db, min_len=0.15)
    if not segs:
        return None
    a, b = max(segs, key=lambda s: s[1] - s[0])
    p = pitch_of(mono[a:b], midi, midi)
    if p is None or abs(p - midi) > 0.5:
        return None
    seg = y[:, max(0, a - int(0.01 * SR)):b + int(0.15 * SR)].copy()
    if in_tune and abs(p - midi) > 0.03:
        from scipy.signal import resample

        seg = resample(seg, int(round(seg.shape[1] * 2 ** ((p - midi) / 12))), axis=1).astype(np.float32)
    f = min(int(0.1 * SR), seg.shape[1])
    seg[:, -f:] *= np.linspace(1, 0, f)
    return seg
