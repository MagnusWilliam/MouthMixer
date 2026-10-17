"""Legato for sampled bowed and blown instruments: a note joined to the one before (no gap) is slurred into it,
past its own bow attack, with a short crossfade and a slight slide in pitch, instead of re-bowed. Notes after a
break start with their full attack. (The user: "a violin has clear note switches with smooth transitions between
connected ones, and yours doesn't".)
"""

from __future__ import annotations

import numpy as np

SR = 44100


def _glide(x: np.ndarray, semis: float, glide_s: float) -> np.ndarray:
    """The first `glide_s` seconds slide in from `semis` semitones away to the note's own pitch (time-varying
    resampling)."""
    n = x.shape[1]
    g = min(int(glide_s * SR), n)
    if g < 2 or abs(semis) < 1e-3:
        return x
    ratio = np.ones(n)
    ratio[:g] = 2 ** (np.linspace(semis, 0, g) / 12)
    pos = np.cumsum(ratio) - ratio[0]
    pos = pos[pos < n - 1]
    i0 = pos.astype(np.int64)
    fr = pos - i0
    out = x[:, i0] * (1 - fr) + x[:, i0 + 1] * fr
    return out.astype(np.float32)


def render(render_note, notes: list[tuple], total_sec: float, join_gap: float = 0.06, skip: float = 0.12,
           xfade: float = 0.07, glide: float = 0.05) -> np.ndarray:
    """`notes` [(start, length, pitch, velocity)]; `render_note(length, pitch, velocity)` -> stereo buffer of one
    note starting at 0. Joined notes are slurred."""
    n_total = int(total_sec * SR)
    out = np.zeros((2, n_total), np.float32)
    notes = sorted(notes, key=lambda n: n[0])
    prev_end, prev_pitch = -9.0, None
    for s, l, p, v in notes:
        joined = prev_pitch is not None and s - prev_end <= join_gap
        if joined:  # the note starts past its attack, slides in from the last pitch and crossfades in
            buf = render_note(l + skip + xfade, p, v)[:, int(skip * SR):]
            buf = _glide(buf, prev_pitch - p, glide)
            k = min(int(xfade * SR), buf.shape[1])
            buf[:, :k] *= np.sin(np.linspace(0, np.pi / 2, k)) ** 2
            a = int((s - xfade / 2) * SR)
            # the note before fades out under it
            e = a + k
            f = np.cos(np.linspace(0, np.pi / 2, k)) ** 2
            seg = out[:, max(0, a):min(n_total, e)]
            seg *= f[: seg.shape[1]] if a >= 0 else f[-a:][: seg.shape[1]]
            out[:, min(n_total, e):min(n_total, e + int(0.4 * SR))] *= 0  # nothing of the old note after the slur
        else:
            buf = render_note(l, p, v)
            a = int(s * SR)
        if a < 0:
            buf, a = buf[:, -a:], 0
        m = min(buf.shape[1], n_total - a)
        if m > 0:
            out[:, a:a + m] += buf[:, :m]
        prev_end, prev_pitch = s + l, p
    return out
