"""Slurred (joined) notes: no new attack, a smooth handover, the new pitch after it."""

import numpy as np

from mouthmixer.arrange import legato as L

SR = 44100


def bowed(length, pitch, vel):
    """A test 'bowed' note: a loud scratchy attack (first 60 ms), then a steady tone."""
    t = np.arange(int(length * SR)) / SR
    f = 440 * 2 ** ((pitch - 69) / 12)
    x = 0.3 * np.sin(2 * np.pi * f * t)
    x[: int(0.06 * SR)] *= 3.0
    return np.stack([x, x]).astype(np.float32)


def _rms(y, a, b):
    s = y.mean(axis=0)[int(a * SR):int(b * SR)]
    return float(np.sqrt(np.mean(s ** 2)))


def test_joined_notes_slur_without_a_new_attack():
    y = L.render(bowed, [(0.0, 0.5, 69, 90), (0.5, 0.5, 71, 90), (1.5, 0.4, 69, 90)], 2.2)
    steady = _rms(y, 0.3, 0.45)
    assert _rms(y, 0.5, 0.56) < 1.5 * steady  # the slur: no bow attack at 0.5 s
    assert _rms(y, 1.5, 1.56) > 2.0 * steady  # after a break the note is bowed again
    import librosa

    f0, vo, _ = librosa.pyin(y.mean(axis=0)[int(0.7 * SR):int(0.95 * SR)], fmin=300, fmax=600, sr=SR)
    assert abs(float(np.nanmedian(librosa.hz_to_midi(f0[vo]))) - 71) < 0.1
