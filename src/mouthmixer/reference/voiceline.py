"""A sing-along guide that follows a vocal stem's pitch curve instead of chopping it into notes.

Notes squeezed out of a voice lose its slides and vibrato ("too muted") and break every transition into steps
("choppy"); octave errors in the pitch tracker show up as spikes. Here: pYIN's pitch curve with a low voicing
threshold and a gate relative to the *local* level (so a quiet low rap counts), octave jumps folded back to the
phrase's line, single-frame spikes removed, short gaps glided over; then a soft harmonic tone that follows that
curve and the stem's own loudness envelope. `notes()` still gives a note list (for writing melodies).
"""

from __future__ import annotations

import numpy as np

SR = 44100
HOP = 256


def contour(x: np.ndarray, fmin: float = 55.0, fmax: float = 1100.0, voicing: float = 0.01,
            local_gate_db: float = -36.0) -> tuple[np.ndarray, np.ndarray]:
    """(f0 in MIDI per frame, NaN where silent; loudness per frame, linear) of a mono vocal stem."""
    import librosa
    from scipy.ndimage import maximum_filter1d, median_filter

    f0, _, prob = librosa.pyin(x, fmin=fmin, fmax=fmax, sr=SR, hop_length=HOP, frame_length=2048)
    rms = librosa.feature.rms(y=x, hop_length=HOP, frame_length=2048)[0][: len(f0)]
    fr = SR / HOP
    local = maximum_filter1d(rms, size=int(3 * fr))  # the loudest moment within 3 s
    on = (prob > voicing) & np.isfinite(f0) & (20 * np.log10(rms / (local + 1e-12) + 1e-12) > local_gate_db)
    m = np.where(on, librosa.hz_to_midi(np.where(on, f0, 100.0)), np.nan)
    # octave errors: fold any frame more than 7 semitones from the running median of the *sung* frames around it
    # (gaps left out: filling them with a song-wide average let a short octave dive through)
    vi = np.flatnonzero(on)
    if len(vi):
        ref_v = median_filter(m[vi], size=max(3, int(0.4 * fr) // 2 * 2 + 1), mode="nearest")
        d = m[vi] - ref_v
        m[vi] = np.where(d > 7, m[vi] - 12, np.where(d < -7, m[vi] + 12, m[vi]))
    # single-frame spikes: a 5-frame median inside voiced runs
    sm = m.copy()
    idx = np.flatnonzero(on)
    runs = np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1) if len(idx) else []
    for r in runs:
        if len(r) < int(0.06 * fr):  # a voiced blip under 60 ms is noise
            sm[r] = np.nan
            continue
        sm[r] = median_filter(m[r], size=min(5, len(r) // 2 * 2 + 1), mode="nearest")
    # a short run (under 150 ms) more than 5 semitones from both its neighbours is a tracking error: drop it
    idx = np.flatnonzero(np.isfinite(sm))
    runs = np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1) if len(idx) else []
    for i, r in enumerate(runs):
        if len(r) >= int(0.15 * fr) or not 0 < i < len(runs) - 1:
            continue
        here, before, after = np.median(sm[r]), sm[runs[i - 1][-1]], sm[runs[i + 1][0]]
        if abs(here - before) > 5 and abs(here - after) > 5:
            sm[r] = np.nan
    # glide over gaps under 120 ms between voiced runs (a consonant, not a breath)
    valid = np.flatnonzero(np.isfinite(sm))
    for a, b in zip(valid[:-1], valid[1:]):
        if 1 < b - a <= int(0.12 * fr):
            sm[a:b + 1] = np.linspace(sm[a], sm[b], b - a + 1)
    return sm, rms


def synth(f0_midi: np.ndarray, loud: np.ndarray, n_samples: int, brightness: float = 0.35) -> np.ndarray:
    """A soft voice-like tone (six harmonics, gently rolled off) following the pitch curve and loudness."""
    t_frames = np.arange(len(f0_midi)) * HOP
    ts = np.arange(n_samples)
    voiced = np.isfinite(f0_midi)
    hz = 440.0 * 2 ** ((np.nan_to_num(f0_midi, nan=60.0) - 69) / 12)
    hz_s = np.interp(ts, t_frames, hz)
    amp = np.interp(ts, t_frames, np.where(voiced, loud, 0.0))
    # 10 ms smoothing of the level so it doesn't click at the edges of phrases
    k = int(0.01 * SR)
    amp = np.convolve(amp, np.ones(k) / k, mode="same")
    ph = 2 * np.pi * np.cumsum(hz_s) / SR
    tone = sum((brightness ** (h - 1)) * np.sin(h * ph) for h in range(1, 7))
    out = tone * amp
    pk = np.abs(out).max() or 1.0
    return (out / pk * 0.7).astype(np.float32)


def notes(f0_midi: np.ndarray, min_len: float = 0.09) -> list[dict]:
    """The curve as notes (for writing melodies): runs that hold within half a semitone, held into the next."""
    fr = SR / HOP
    out, start = [], None
    q = np.round(f0_midi)
    for i in range(len(q) + 1):
        if start is not None and (i == len(q) or not np.isfinite(q[i]) or q[i] != q[start]):
            if (i - start) / fr >= min_len:
                out.append({"t": round(start / fr, 4), "dur": round((i - start) / fr, 4), "pitch": int(q[start])})
            start = None
        if i < len(q) and np.isfinite(q[i]) and start is None:
            start = i
    return out
