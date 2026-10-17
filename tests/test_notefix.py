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


def test_in_key_drops_weak_off_key_bleed_but_keeps_real_notes():
    n = SR * 2
    x = _tone(60, 0.2, 1.8, n) + _tone(66, 0.2, 1.8, n, amp=0.01)  # C4 loud; a faint F#4 (bleed)
    C = NF.cqt_db(x)
    notes = [{"t": 0.3, "dur": 1.0, "pitch": 60}, {"t": 0.3, "dur": 1.0, "pitch": 66}]
    scale = {0, 2, 4, 5, 7, 9, 11}
    kept = NF.in_key(notes, C, scale, lambda t: {0, 4, 7})
    assert [k["pitch"] for k in kept] == [60]
    loud = _tone(66, 0.2, 1.8, n, amp=0.5)
    assert NF.in_key([{"t": 0.3, "dur": 1.0, "pitch": 66}], NF.cqt_db(loud), scale, lambda t: set())  # clearly played
    assert NF.in_key([{"t": 0.3, "dur": 1.0, "pitch": 66}], C, scale, lambda t: {6})  # in the chord: kept


def test_measured_leslie_pulses_at_its_rate():
    from scipy.signal import welch

    from mouthmixer.arrange import synths as SY

    x = SY.organ([(0.0, 3.0, 62, 100)], 3.2, "cyn").mean(axis=0)
    env = np.abs(x[: int(3.0 * SR)]).reshape(-1, 441).max(axis=1)  # every 10 ms
    f, p = welch(env - env.mean(), fs=100, nperseg=128)
    assert abs(f[np.argmax(p * (f > 1))] - 4.7) < 0.8
    assert 20 * np.log10(np.percentile(env[20:], 90) / np.percentile(env[20:], 10)) > 8


def test_strum_spreads_chords_like_a_pick():
    chord = [{"t": 1.0, "dur": 0.5, "pitch": p, "amp": 0.5} for p in (52, 59, 64, 67)]
    down = NF.strum(chord, beat_of=lambda t: 0.0)  # on the beat: a downstroke, low to high
    assert [n["pitch"] for n in sorted(down, key=lambda n: n["t"])] == [52, 59, 64, 67]
    assert abs(down[-1]["t"] - 1.0 - 3 * 0.011) < 1e-6 and down[0]["amp"] > down[-1]["amp"]
    up = NF.strum(chord, beat_of=lambda t: 0.25)  # the 16th after the beat: an upstroke, high to low
    assert [n["pitch"] for n in sorted(up, key=lambda n: n["t"])] == [67, 64, 59, 52]
    apart = NF.strum([{"t": 0.0, "dur": 0.2, "pitch": 60}, {"t": 0.5, "dur": 0.2, "pitch": 62}])
    assert [n["t"] for n in apart] == [0.0, 0.5]  # separate notes are not a strum


def test_gate_drops_notes_found_in_near_silence():
    n = SR * 3
    x = _tone(60, 0.2, 1.2, n) + _tone(64, 2.0, 2.8, n, amp=0.0003)  # a played note, then -60 dB "noise"
    notes = [{"t": 0.3, "dur": 0.5, "pitch": 60}, {"t": 2.1, "dur": 0.5, "pitch": 64}]
    assert [k["pitch"] for k in NF.gate(notes, x)] == [60]


def test_chart_names_chords_and_sounding_keeps_to_chord_tones():
    from mouthmixer.reference import chordchart as CC

    assert CC.name_chord(10, {10: 1, 1: 1, 5: 1, 8: 0.8}) == "Bbm7"
    assert CC.name_chord(6, {6: 1, 10: 1, 1: 1, 5: 1}) == "Gbmaj7"
    beat_of = lambda t: t * 2  # 120 BPM
    bass = [{"t": 0.0, "dur": 0.95, "pitch": 34}, {"t": 1.0, "dur": 0.95, "pitch": 30}]
    harm = [{"t": 0.0, "dur": 0.95, "pitch": p, "amp": 0.6} for p in (61, 65, 68)] + \
           [{"t": 1.0, "dur": 0.95, "pitch": p, "amp": 0.6} for p in (61, 65, 70)]
    ch = CC.chart(bass, harm, beat_of, 1)
    assert [c["name"] for c in ch] == ["Bbm7", "Gbmaj7"]
    # a spectrum loudest at a non-chord tone (B) picks the strongest chord tones instead
    C = np.full((84, 10), -80.0)
    for m, db in ((71, -1.0), (70, -3.0), (65, -6.0), (58, -30.0)):
        C[m - 24] = db
    assert CC.sounding(C, 0, 10, {10, 1, 5}, 55, 80, 3) == [65, 70]


def test_sounding_skips_overtones():
    from mouthmixer.reference import chordchart as CC

    C = np.full((84, 4), -80.0)
    C[58 - 24], C[70 - 24], C[65 - 24] = -1.0, -9.0, -6.0  # Bb3 loud, its octave quieter, F4 a real voice
    assert CC.sounding(C, 0, 4, {10, 5}, 50, 80, 3) == [58, 65]


def test_skyline_and_clean_back():
    # a chord with a melody note on top, then a melody note with a stray short note just under it
    notes = [{"t": 0.0, "dur": 2.0, "pitch": p, "amp": 0.6} for p in (46, 53, 58, 72)] + \
            [{"t": 1.0, "dur": 0.5, "pitch": 74, "amp": 0.6}, {"t": 1.0, "dur": 0.2, "pitch": 70, "amp": 0.4},
             {"t": 1.5, "dur": 0.2, "pitch": 50, "amp": 0.4}]
    mel, back = NF.skyline(notes)
    assert [n["pitch"] for n in mel] == [72, 74]
    kept = NF.clean_back(back, mel)
    assert sorted(n["pitch"] for n in kept) == [46, 53, 58]  # 70 (just under the melody) and the lone short 50 go


def test_ringing_counts_strings():
    C = np.full((84, 40), -80.0)
    for m in (52, 56, 59, 64):  # a four-string strum
        C[m - 24, :] = -3.0
    assert NF.ringing(C, 0.0) == 4
    C2 = np.full((84, 40), -80.0)
    C2[64 - 24, :] = -1.0
    assert NF.ringing(C2, 0.0) == 1
