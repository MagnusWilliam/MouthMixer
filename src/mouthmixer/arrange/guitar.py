"""How a guitar plays, as opposed to a piano (Color Your Night's clean electric, measured; PERSONA_PRODUCTION 11).

- A strum's level drops fast off the pick and then fades steadily, and it stays **bright** while it rings (a clean
  electric into a compressor). A sampled note left alone holds its level and darkens as its overtones die, which
  is how a piano behaves: the user heard "it sounds like a piano". `shape()` holds each strum to a target fade and
  keeps its top end from dying.
- An upstroke catches only the top strings, lighter; a downstroke all of them, low strings first (`upstroke()`).
- A hammer-on, pull-off or slide changes the note without picking: soft, joined to the note before.
- The part is widened like the reference's (its left and right were negatively correlated): `widen()`.
"""

from __future__ import annotations

import numpy as np

SR = 44100
# Color Your Night's isolated strums (111 of them): level in dB under the peak at 20/50/100/200/350 ms
CYN_FADE = ((0.0, 0.0), (0.02, -6.5), (0.05, -5.5), (0.1, -6.4), (0.2, -9.7), (0.35, -13.5), (1.0, -24.0), (3.0, -40.0))


def _smooth_db(x: np.ndarray, win: float = 0.01) -> np.ndarray:
    k = max(1, int(win * SR))
    from scipy.signal import fftconvolve

    e = np.sqrt(np.abs(fftconvolve(x ** 2, np.ones(k) / k, mode="same"))) + 1e-9
    return 20 * np.log10(e)


def shape(buf: np.ndarray, fade=CYN_FADE, bright: bool = True, split_hz: float = 1500.0,
          max_boost_db: float = 6.0, pick_db: float = 3.0) -> np.ndarray:
    """One strum (stereo buffer starting at its attack) held to a target fade (None: left as it is) (dB under the peak by time) and, with
    `bright`, its top end (over `split_hz`) kept near its share of the first 30 ms instead of dying away, with the
    pick's click (`pick_db` on the top end over the first 25 ms; the reference's attacks were ~2-3 dB brighter)."""
    from scipy.signal import butter, sosfiltfilt

    mono = buf.mean(axis=0)
    n = buf.shape[1]
    if n < int(0.03 * SR) or np.abs(mono).max() < 1e-7:
        return buf
    out = buf.astype(np.float64)
    if bright:
        sos = butter(2, split_hz, "high", fs=SR, output="sos")
        hi = sosfiltfilt(sos, out, axis=1)
        lo = out - hi
        eh, el = _smooth_db(hi.mean(axis=0), 0.03), _smooth_db(lo.mean(axis=0), 0.03)
        k0 = int(0.03 * SR)
        r0 = float(np.median((eh - el)[:k0]))
        boost = np.clip(r0 - (eh - el), 0.0, max_boost_db)
        boost[el < el.max() - 50] = 0.0  # not in the silence after it
        k_pick = int(0.025 * SR)
        boost[:k_pick] += pick_db * np.linspace(1, 0, k_pick) ** 0.5
        out = lo + hi * (10 ** (boost / 20))[None, :]
    if fade is None:  # brightness and pick only; the level is left to follow a reference (a fixed fade chopped
        return out.astype(np.float32)  # long chords: the user's "can't hold long notes")
    e = _smooth_db(out.mean(axis=0))
    pk = int(np.argmax(e[: int(0.05 * SR)]))
    t = (np.arange(n) - pk) / SR
    target = np.interp(t, [p[0] for p in fade], [p[1] for p in fade])
    gain_db = np.clip(target - (e - e[pk]), -30.0, 3.0)
    gain_db[:pk] = 0.0
    from scipy.signal import fftconvolve

    k = int(0.005 * SR)
    gain_db = fftconvolve(gain_db, np.ones(k) / k, mode="same")  # no clicks from the gain itself
    return (out * (10 ** (gain_db / 20))[None, :]).astype(np.float32)


def upstroke(pitches: list[int], keep: int = 3) -> list[int]:
    """An upstroke catches the top strings only."""
    return sorted(pitches)[-keep:]


def widen(x: np.ndarray, amount: float = 0.8, delay_ms: float = 13.0, rate_hz: float = 0.6) -> np.ndarray:
    """A stereo widener: the side signal is a slowly modulated delayed copy, added to one side and taken from the
    other (left and right partly opposed, like the reference's guitar)."""
    mid = x.mean(axis=0).astype(np.float64)
    n = len(mid)
    t = np.arange(n)
    d = (delay_ms + 2.0 * np.sin(2 * np.pi * rate_hz * t / SR)) * SR / 1000
    pos = np.clip(t - d, 0, n - 1)
    i0 = pos.astype(np.int64)
    fr = pos - i0
    side = mid[i0] * (1 - fr) + mid[np.minimum(i0 + 1, n - 1)] * fr
    return np.stack([mid + amount * side, mid - amount * side]).astype(np.float32) / (1 + amount * 0.5)
