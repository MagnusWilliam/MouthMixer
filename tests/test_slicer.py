"""Cutting a chromatic scale recording into one-note samples."""

import numpy as np

from mouthmixer.arrange import slicer as S


def test_note_names():
    assert S.midi_of("C4") == 60 and S.midi_of("Bb4") == 70 and S.midi_of("C#5") == 73 and S.midi_of("G3") == 55
    assert S.note_name(70) == "A#4"


def test_slices_a_scale_into_its_notes(tmp_path):
    import soundfile as sf

    sr, parts = S.SR, []
    for m in (60, 61, 62, 63):  # four notes, a breath between
        t = np.arange(int(0.6 * sr)) / sr
        f = 440 * 2 ** ((m - 69 - 0.2) / 12)  # played 20 cents flat
        tone = 0.3 * (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t)) * np.minimum(1, t / 0.03)
        parts += [tone, np.zeros(int(0.3 * sr))]
    x = np.concatenate(parts)
    p = tmp_path / "scale.wav"
    sf.write(str(p), np.stack([x, x]).T, sr)
    notes = S.slice_scale(p, 60, 63)
    assert [k for k, _ in notes] == [60, 61, 62, 63]
    assert all(0.55 < seg.shape[1] / sr < 0.9 for _, seg in notes)
    import librosa

    f0, vo, _ = librosa.pyin(notes[0][1].mean(axis=0), fmin=200, fmax=400, sr=sr)
    assert abs(float(np.nanmedian(librosa.hz_to_midi(f0[vo]))) - 60) < 0.08  # tuned onto the note (pYIN reads in 10-cent steps)


def test_trim_note_cuts_silence_and_tunes(tmp_path):
    import soundfile as sf

    sr = S.SR
    t = np.arange(int(1.0 * sr)) / sr
    f = 440 * 2 ** (0.25 / 12)  # 25 cents sharp
    tone = 0.3 * (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t)) * np.minimum(1, t / 0.03)
    x = np.concatenate([np.zeros(int(0.5 * sr)), tone, np.zeros(int(0.7 * sr))])
    p = tmp_path / "a4.wav"
    sf.write(str(p), np.stack([x, x]).T, sr)
    seg = S.trim_note(p, 69)
    assert seg is not None and 1.0 < seg.shape[1] / sr < 1.35
    import librosa

    f0, vo, _ = librosa.pyin(seg.mean(axis=0), fmin=300, fmax=600, sr=sr)
    assert abs(float(np.nanmedian(librosa.hz_to_midi(f0[vo]))) - 69) < 0.08
