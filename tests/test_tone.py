"""Tone curves fitted to a reference (arrange/tone.py), toned instruments and kit parts, keys that ring."""

import json

import numpy as np

from mouthmixer.arrange import tone


def _noise(seed=0, n=44100 * 3):
    return np.random.default_rng(seed).normal(0, 0.1, n).astype(np.float32)


def test_fit_brings_an_instrument_to_the_reference_shape():
    ref = tone.apply(_noise()[None, :], [0] * 12 + [-12, -12, -12, -12, -12] + [0] * 9)[0]  # a dull "reference"
    mine = _noise(1)  # bright
    before = np.sqrt(np.mean((tone.bands(ref) - tone.bands(mine)) ** 2))
    g = tone.fit(ref, lambda: mine)
    after = np.sqrt(np.mean((tone.bands(ref) - tone.bands(tone.apply(mine[None, :], g)[0])) ** 2))
    assert after < before / 2 and min(g[12:17]) < -6
    n = tone.neutral(g, 9)
    assert abs(np.median(n)) < 0.05 and max(abs(v) for v in n) <= 9


def test_curves_are_saved_and_toned_keys_render_through_them(tmp_path, monkeypatch):
    from mouthmixer.arrange import instruments as I
    from mouthmixer.arrange import styles  # noqa: F401
    from mouthmixer.studio import refkit as K

    monkeypatch.setattr(tone, "ROOT", tmp_path)
    cut = [0.0] * 14 + [-15.0] * 12  # everything over 1 kHz down 15 dB
    tone.save("t", "synth:saw_lead", cut)
    assert json.loads((tmp_path / "t.json").read_text())["synth:saw_lead"] == cut
    notes = [(0.05, 1.0, 69, 100)]
    plain = I.render("synth:saw_lead", notes, 1.2, np.random.default_rng(0)).mean(axis=0)
    toned = I.render(K.toned("synth:saw_lead", "t"), notes, 1.2, np.random.default_rng(0)).mean(axis=0)
    assert tone.bands(toned)[18] < tone.bands(plain)[18] - 8  # 2 kHz
    assert I.handles("synth:saw_lead@t") and I.available("synth:saw_lead@t")
    from mouthmixer.arrange.styles import INSTRUMENTS

    assert INSTRUMENTS["synth:saw_lead@t"] == INSTRUMENTS["synth:saw_lead"]


def test_kit_parts_take_their_own_curve(monkeypatch):
    from mouthmixer.arrange import instruments as I

    base = dict(I.KITS["kit:unruly"])
    flat = dict(base, parts={36: {"key": 36}}, bus=None)
    dull = dict(base, parts={36: {"key": 36, "curve": [0] * 10 + [-18] * 16}}, bus=None)
    monkeypatch.setitem(I.KITS, "kit:t_flat", flat)
    monkeypatch.setitem(I.KITS, "kit:t_dull", dull)
    inst = I.instrument("kit:unruly")
    if inst is None:  # the library isn't installed on this machine
        return
    a = I.render_kit("kit:t_flat", inst, [(0.0, 0.2, 36, 110)], 0.6, np.random.default_rng(0)).mean(axis=0)
    b = I.render_kit("kit:t_dull", inst, [(0.0, 0.2, 36, 110)], 0.6, np.random.default_rng(0)).mean(axis=0)
    assert tone.bands(b)[16] < tone.bands(a)[16] - 8  # 1.6 kHz: the click dulled


def test_keys_ring_with_the_pedal_and_legato():
    from mouthmixer.studio import refkit as K

    plan = K.Plan(100, 0, "major", [("A", "verse", 2, 2)], {"verse": ["Cmaj7", "Fmaj7"]})
    dry = K.comp(plan, {2: "x-------x-------"}, rng=np.random.default_rng(0))
    wet = K.comp(plan, {2: "x-------x-------"}, rng=np.random.default_rng(0), pedal=True)
    assert max(l_ for _, l_, _, _ in dry) < 2.0 <= min(l_ for s, l_, _, _ in wet if s < 4)  # rings into the next chord
    held = K.lengthen([(0.0, 0.25, 60, 90), (1.0, 0.25, 62, 90)], max_gap=2.0, overlap=0.08)
    assert abs(held[0][1] - 1.08) < 1e-9


def test_fixed_vel_part_is_one_sound_at_a_level(monkeypatch):
    """A ghost snare is the backbeat snare quieter: the same sample, its velocity read as dB under 127."""
    from mouthmixer.arrange import instruments as I

    base = dict(I.KITS["kit:unruly"])
    monkeypatch.setitem(I.KITS, "kit:t_fixed", dict(base, parts={38: {"key": 38, "fixed_vel": 100, "vel_db": 0.5}}, bus=None))
    inst = I.instrument("kit:unruly")
    if inst is None:
        return
    loud = I.render_kit("kit:t_fixed", inst, [(0.0, 0.2, 38, 127)], 0.4, np.random.default_rng(0)).mean(axis=0)
    soft = I.render_kit("kit:t_fixed", inst, [(0.0, 0.2, 38, 87)], 0.4, np.random.default_rng(0)).mean(axis=0)
    ratio = np.sqrt(np.mean(soft ** 2)) / np.sqrt(np.mean(loud ** 2))
    assert abs(20 * np.log10(ratio) + 20) < 0.5  # 40 steps x 0.5 dB
    assert np.allclose(soft / ratio, loud, atol=1e-4)  # the same sound


def test_measure_tuning_pulls_a_sharp_sample_onto_its_note(tmp_path, monkeypatch):
    """A sample recorded 20 cents sharp is measured and corrected when the instrument loads."""
    import soundfile as sf

    from mouthmixer.arrange import instruments as I

    sr = 44100
    t = np.arange(int(1.2 * sr)) / sr
    f = 440 * 2 ** (0.2 / 12)
    x = 0.3 * (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t))
    sf.write(str(tmp_path / "a4.wav"), np.stack([x, x]).T, sr)
    (tmp_path / "t.sfz").write_text("<region> sample=a4.wav key=69\n")
    monkeypatch.setitem(I.SAMPLED, "sfz:t_sharp", {"src": str(tmp_path / "t.sfz"), "gm": "x", "family": "x", "range": (60, 80)})
    monkeypatch.setattr(I, "TUNING", tmp_path / "tuning")
    I._CACHE.pop("sfz:t_sharp", None)
    fix = I.measure_tuning("sfz:t_sharp")
    assert abs(list(fix.values())[0] - 20) < 4
    r = I.instrument("sfz:t_sharp").regions[0]
    assert abs(r.tune + list(fix.values())[0]) < 1e-6
    I._CACHE.pop("sfz:t_sharp", None)
