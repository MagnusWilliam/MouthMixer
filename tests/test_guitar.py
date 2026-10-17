"""How a guitar plays: strum fade and brightness, upstrokes, widening."""

import numpy as np

from mouthmixer.arrange import guitar as G

SR = 44100


def _note(n_s=0.6):
    t = np.arange(int(n_s * SR)) / SR
    # a piano-like note: holds its level, its overtones (3 kHz) die fast
    x = np.sin(2 * np.pi * 220 * t) + np.exp(-t / 0.05) * np.sin(2 * np.pi * 3000 * t)
    return np.stack([x, x]).astype(np.float32) * 0.3


def _db(x, a, b):
    s = x.mean(axis=0)[int(a * SR):int(b * SR)]
    return 20 * np.log10(np.sqrt(np.mean(s ** 2)) + 1e-12)


def test_shape_follows_the_fade_and_keeps_the_top():
    raw = _note()
    y = G.shape(raw)
    drop = _db(y, 0.30, 0.34) - _db(y, 0.0, 0.01)
    assert -16 < drop < -9  # the target says about -13 dB at 350 ms; the raw note barely fades
    assert _db(raw, 0.30, 0.34) - _db(raw, 0.0, 0.01) > -4
    from scipy.signal import butter, sosfilt

    hp = lambda z: sosfilt(butter(4, 2000, "high", fs=SR, output="sos"), z, axis=1)
    share = lambda z, a, b: _db(hp(z), a, b) - _db(z, a, b)
    assert share(y, 0.25, 0.3) > share(raw, 0.25, 0.3) + 4.5  # the top end lifted back (up to the 6 dB cap)


def test_upstroke_and_widen():
    assert G.upstroke([52, 59, 64, 67, 71]) == [64, 67, 71]
    rng = np.random.default_rng(0)
    x = np.tile(rng.normal(0, 0.1, SR), (2, 1)).astype(np.float32)
    w = G.widen(x)
    assert np.corrcoef(w[0], w[1])[0, 1] < 0.5


def test_shape_without_fade_keeps_long_notes():
    raw = _note(1.5)
    y = G.shape(raw, fade=None)
    assert _db(y, 1.3, 1.4) - _db(y, 0.0, 0.01) > -6  # a long chord still rings at 1.3 s
