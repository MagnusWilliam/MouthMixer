"""Instrument tone fitted to a reference stem (docs/PERSONA_PRODUCTION.md section 11).

The user heard our bass as "fuzzy and harsh" next to Color Your Night's, the guitar's pick as harsh, the organ as
muddy; measured on the same notes, our bass had 8-17 dB too much at 0.5-2.5 kHz, the organ 24-33 dB too much
under 63 Hz. A tone curve is the third-octave difference between the reference stem and our instrument playing
the reference's own notes (transcribed), fitted in a few rounds (apply, measure again, correct the rest) and kept
in `assets/tone/<name>.json`. An instrument key with `@<name>` (e.g. `sfz:bass_finger@cyn`) plays the base
instrument through that curve, and skips the role effects that add colour on top (the bass's drive).
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

SR = 44100
CENTRES = [40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630, 800, 1000, 1250, 1600, 2000, 2500, 3150,
           4000, 5000, 6300, 8000, 10000, 12500]
ROOT = Path(__file__).resolve().parents[3] / "assets" / "tone"


def bands(x: np.ndarray) -> np.ndarray:
    """Third-octave band levels (dB) of a mono signal, normalised to the loudest band."""
    from scipy.signal import welch

    f, p = welch(x, SR, nperseg=8192)
    out = np.array([10 * np.log10(p[(f >= c / 2 ** (1 / 6)) & (f < c * 2 ** (1 / 6))].sum() + 1e-20) for c in CENTRES])
    return out - out.max()


def apply(x: np.ndarray, gains) -> np.ndarray:
    """A third-octave graphic EQ: one bell per band (shelves at the ends)."""
    from pedalboard import HighShelfFilter, LowShelfFilter, Pedalboard, PeakFilter

    fx = []
    for i, (c, g) in enumerate(zip(CENTRES, gains)):
        if abs(g) < 0.25:
            continue
        if i == 0:
            fx.append(LowShelfFilter(cutoff_frequency_hz=c * 1.12, gain_db=float(g), q=0.7))
        elif i == len(CENTRES) - 1:
            fx.append(HighShelfFilter(cutoff_frequency_hz=c / 1.12, gain_db=float(g), q=0.7))
        else:
            fx.append(PeakFilter(cutoff_frequency_hz=c, gain_db=float(g), q=4.3))
    return Pedalboard(fx)(x.astype(np.float32), SR) if fx else x.astype(np.float32)


def fit(ref: np.ndarray, render_fn, rounds: int = 4, limit_db: float = 18.0, floor_db: float = -60.0) -> list[float]:
    """The EQ that brings `render_fn()` (mono, our instrument on the reference's notes) to the reference's band
    shape. Bands where the reference is near silent (under `floor_db`) are left alone; neighbours are smoothed."""
    target = bands(ref)
    raw = render_fn()
    g = np.zeros(len(CENTRES))
    for _ in range(rounds):
        cur = bands(apply(raw[None, :], g)[0])
        d = target - cur
        d[target < floor_db] = 0.0
        d = np.convolve(d, [0.25, 0.5, 0.25], mode="same")
        g = np.clip(g + 0.8 * d, -limit_db, limit_db)
    return [round(float(v), 1) for v in g]


def curve(name: str, base: str) -> list[float] | None:
    p = ROOT / f"{name}.json"
    if not p.exists():
        return None
    return json.loads(p.read_text()).get(base)


def neutral(gains, limit_db: float = 12.0) -> list[float]:
    """Level-neutral (the median band at 0 dB) and capped: a curve shapes the tone, it never just turns it up."""
    g = np.array(gains, dtype=float)
    g = np.clip(g - np.median(g), -limit_db, limit_db)
    return [round(float(v), 1) for v in g]


def save(name: str, base: str, gains: list[float]) -> None:
    ROOT.mkdir(parents=True, exist_ok=True)
    p = ROOT / f"{name}.json"
    d = json.loads(p.read_text()) if p.exists() else {}
    d[base] = gains
    p.write_text(json.dumps(d, indent=1))
