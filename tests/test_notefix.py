"""Cleaning transcriptions against the stem (reference/notefix.py) and the pitch-curve vocal guide
(reference/voiceline.py), on synthetic audio."""

import numpy as np

from mouthmixer.reference import notefix as NF
from mouthmixer.reference import voiceline as VL

SR = 44100


def _tone(midi, a, b, n, amp=0.3, wobble=0.0):
    t = np.arange(int(a * SR), int(b * SR)) / SR
    f = 440 * 2 ** ((midi - 69) / 12)
    env = 1 - wobble * (0.5 + 0.5 * np.sin(2 * np.pi * 6 * t))  # a Leslie-like level wobble
    x = np.zeros(n)
    x[int(a * SR):int(a * SR) + len(t)] = amp * env * (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t))
    return x


def test_merge_hold_and_retune_follow_the_stem():
    n = SR * 3
    x = _tone(62, 0.2, 2.2, n, wobble=0.8)  # one D4 held 2 s
    C = NF.cqt_db(x)
    chopped = [{"t": 0.2 + 0.2 * k, "dur": 0.12, "pitch": 62, "amp": 0.5} for k in range(5)]  # fragments to 1.12 s
    merged = NF.merge(chopped, gap=0.12)
    assert len(merged) == 1 and abs(merged[0]["dur"] - 0.92) < 1e-6
    held = NF.hold(merged, C)
    assert held[0]["dur"] > 1.6  # the stem keeps sounding to 2.2 s
    wrong = [{"t": 0.3, "dur": 1.0, "pitch": 63, "amp": 0.5}]  # a semitone sharp
    assert NF.retune(wrong, C)[0]["pitch"] == 62
    assert NF.retune([{"t": 0.3, "dur": 1.0, "pitch": 62, "amp": 0.5}], C)[0]["pitch"] == 62
    p, r, f = NF.roll_f(held, C)
    assert p > 0.6


def test_snap_moves_starts_to_the_attack():
    n = SR * 2
    x = _tone(45, 0.5, 1.2, n)
    out = NF.snap([{"t": 0.53, "dur": 0.5, "pitch": 45}], x)
    assert abs(out[0]["t"] - 0.5) < 0.02 and out[0]["dur"] > 0.5


def test_voice_guide_follows_a_glide_and_drops_octave_errors():
    n = SR * 3
    t = np.arange(n) / SR
    midi = np.where(t < 1.5, 60 + 4 * t / 1.5, 64.0)  # a slide from C4 up to E4, then held
    f = 440 * 2 ** ((midi - 69) / 12)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = 0.3 * (np.sin(ph) + 0.4 * np.sin(2 * ph) + 0.2 * np.sin(3 * ph))
    x[int(1.0 * SR):int(1.08 * SR)] = 0.3 * np.sin(np.cumsum(np.full(int(0.08 * SR), 2 * np.pi * 130.8 / SR)))  # C3 blip
    m, loud = VL.contour(x.astype(np.float32))
    fr = SR / VL.HOP
    seg = m[int(0.2 * fr):int(2.8 * fr)]
    assert np.mean(np.isfinite(seg)) > 0.85
    d = np.abs(np.diff(seg[np.isfinite(seg)]))
    assert (d > 5).sum() <= 2  # no octave dive left
    assert abs(np.nanmedian(m[int(2.0 * fr):int(2.8 * fr)]) - 64) < 0.5
    y = VL.synth(m, loud, n)
    assert y.shape == (n,) and np.isfinite(y).all() and np.abs(y).max() > 0.1
    ns = VL.notes(m)
    assert ns and abs(ns[-1]["pitch"] - 64) <= 1
