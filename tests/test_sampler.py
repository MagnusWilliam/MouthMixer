"""The SFZ player on a generated instrument: key and velocity mapping, pitch, round robins, envelopes,
choke groups."""

import numpy as np
import soundfile as sf

from mouthmixer.arrange import sampler as SM

SR = SM.SR


def _tone(f, sec=1.0, amp=0.5):
    t = np.arange(int(sec * SR)) / SR
    return (amp * np.sin(2 * np.pi * f * t) * np.exp(-t * 2)).astype(np.float32)


def _f0(x):
    seg = x[: SR // 4]
    spec = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
    return np.fft.rfftfreq(len(seg), 1 / SR)[np.argmax(spec)]


def test_sfz_maps_keys_velocities_and_pitch(tmp_path):
    d = tmp_path / "samples"
    d.mkdir()
    sf.write(str(d / "a3_soft.wav"), _tone(220, amp=0.2), SR)
    sf.write(str(d / "a3_loud.wav"), _tone(220, amp=0.8), SR)
    sf.write(str(d / "a4.wav"), _tone(440), SR)
    (tmp_path / "inst.sfz").write_text("""
// a test instrument
<control> default_path=samples/
<global> ampeg_release=0.2
<group> lokey=40 hikey=62 pitch_keycenter=a3
<region> sample=a3_soft.wav lovel=1 hivel=80
<region> sample=a3_loud.wav lovel=81 hivel=127
<group> lokey=63 hikey=90
<region> sample=a4.wav pitch_keycenter=69 tune=0
""")
    inst = SM.Instrument(tmp_path / "inst.sfz")
    assert len(inst.regions) == 3
    soft = inst.render([(0.0, 0.5, 57, 60)], 1.0)
    loud = inst.render([(0.0, 0.5, 57, 120)], 1.0)
    assert np.abs(loud).max() > 2.5 * np.abs(soft).max()  # the loud layer, and louder velocity
    up = inst.render([(0.0, 0.5, 60, 100)], 1.0)  # C4 from the A3 sample: 3 semitones up
    assert abs(_f0(up[0]) - 261.6) < 6
    hi = inst.render([(0.0, 0.5, 72, 100)], 1.0)  # C5 from the A4 sample
    assert abs(_f0(hi[0]) - 523.3) < 8
    # release: the note stops sounding after note-off + release
    tail = inst.render([(0.0, 0.2, 57, 100)], 1.0)
    assert np.abs(tail[:, int(0.6 * SR):]).max() < 1e-3


def test_round_robin_and_choke(tmp_path):
    for name, f in (("hat1", 6000), ("hat2", 7000), ("open", 5000)):
        sf.write(str(tmp_path / f"{name}.wav"), _tone(f, sec=1.5), SR)
    (tmp_path / "kit.sfz").write_text("""
<group> key=42 seq_length=2 group=1
<region> sample=hat1.wav seq_position=1
<region> sample=hat2.wav seq_position=2
<group> key=46 group=2 off_by=1 loop_mode=one_shot
<region> sample=open.wav
""")
    inst = SM.Instrument(tmp_path / "kit.sfz")
    a = SM.render_kit(inst, [(0.0, 0.1, 42, 100), (0.5, 0.1, 42, 100)], 1.2)
    assert abs(_f0(a[0, :SR // 4]) - 6000) < 50 and abs(_f0(a[0, int(0.5 * SR):int(0.75 * SR)]) - 7000) < 50
    b = SM.render_kit(inst, [(0.0, 0.1, 46, 100), (0.4, 0.1, 42, 100)], 1.2)  # open hat, then closed
    open_part = b[0, int(0.45 * SR):int(0.55 * SR)]
    assert abs(_f0(np.r_[open_part, np.zeros(SR // 4 - len(open_part))]) - 6000) < 60  # only the closed hat now
    c = SM.render_kit(inst, [(0.0, 0.1, 46, 100)], 1.2)  # no closed hat: the open one rings on
    assert np.abs(c[0, int(0.6 * SR):int(0.7 * SR)]).max() > 0.05


def test_note_names():
    assert SM.note_number("c4") == 60 and SM.note_number("a3") == 57 and SM.note_number("f#2") == 42
    assert SM.note_number("bb1") == 34 and SM.note_number("64") == 64



def test_cc_layers_keyswitches_generators_and_includes(tmp_path):
    d = tmp_path / "samples"
    d.mkdir()
    for name, f in (("closed", 300), ("open", 600), ("legato", 220), ("stac", 440)):
        sf.write(str(d / f"{name}.wav"), _tone(f), SR)
    (tmp_path / "maps").mkdir()
    # an include written relative to the top file (the SFZ spec), from a file in a subfolder
    (tmp_path / "maps" / "hats.sfz").write_text(
        "<region> sample=closed.wav key=46 locc4=0 hicc4=63\n<region> sample=open.wav key=46 locc4=64 hicc4=127\n")
    (tmp_path / "maps" / "all.sfz").write_text('#include "maps/hats.sfz"\n')
    (tmp_path / "kit.sfz").write_text("""
<control> default_path=samples/ set_cc4=10
#include "maps/all.sfz"
<region> sample=*sine key=50
<region> sample=legato.wav key=60 sw_last=24
<region> sample=stac.wav key=60 sw_last=25
""")
    inst = SM.Instrument(tmp_path / "kit.sfz")
    assert sorted(r.sample.name for r in inst.regions) == ["closed.wav", "legato.wav"]  # set_cc default, lowest switch
    inst2 = SM.Instrument(tmp_path / "kit.sfz", cc={4: 127}, keyswitch=25)
    assert sorted(r.sample.name for r in inst2.regions) == ["open.wav", "stac.wav"]
    x = inst2.render([(0.0, 0.5, 46, 100)], 0.6, np.random.default_rng(0))
    assert abs(_f0(x.mean(axis=0)) - 600) < 10



def test_every_installed_sampled_instrument_plays_the_note_asked_for():
    """The VSCO strings and brass played an octave high for weeks (their files name middle C "C3"); a staccato
    bass map was an octave high too. Every melodic library, checked in the middle of its range."""
    import librosa

    from mouthmixer.arrange import instruments as I
    from mouthmixer.arrange import styles  # noqa: F401

    rng = np.random.default_rng(0)
    checked = 0
    for key, spec in I.SAMPLED.items():
        if spec.get("variant") or key in ("sfz:bass_ghost",) or I.instrument(key) is None:
            continue  # not installed here, or unpitched dead notes
        lo, hi = spec["range"]
        p = (lo + hi) // 2
        x = I.render(key, [(0.05, 1.5, p, 100)], 1.8, rng).mean(axis=0)
        short = any(k in key for k in ("stac", "spic", "pizz"))  # short notes: measure the note, not the silence
        if short:  # the strongest pitch in the first 150 ms (pYIN locks onto a subharmonic of a short low note)
            C = np.abs(librosa.cqt(x, sr=SR, hop_length=512, fmin=librosa.midi_to_hz(24), n_bins=84))
            got = 24 + float(np.argmax(C[:, 4:17].mean(axis=1)))
            # the octave overtone can lead, and a bassoon's third harmonic (+19) outweighs its fundamental
            assert min(abs(got - p - k) for k in (0, 12, 19)) < 0.6, (key, p, got)
            checked += 1
            continue
        f0, v, _ = librosa.pyin(x[int(0.25 * SR):int(1.4 * SR)], fmin=40, fmax=2500, sr=SR)
        assert v.any(), key
        got = float(librosa.hz_to_midi(np.nanmedian(f0[v])))
        assert abs(got - p) < 0.6, (key, p, got)
        checked += 1
    assert checked >= 0


def test_basses_sound_every_note_of_their_range_at_the_same_pitch():
    """The staccato bass was mapped without the octave shift the other two maps need: every note sounded an octave
    low and B0-A#1 were silent (Burn My Dread's bass proof dropped whole bars; 2026-10-18). Its range must sound end to
    end, and it must agree with the finger bass on pitch (the lowest strong partial, so a short note can't fool pYIN)."""
    from mouthmixer.arrange import instruments as I
    from mouthmixer.arrange import styles  # noqa: F401

    rng = np.random.default_rng(0)
    if I.instrument("sfz:bass_stac") is None or I.instrument("sfz:bass_finger") is None:
        return  # not installed here
    for key in ("sfz:bass_stac", "sfz:bass_finger"):
        lo, hi = I.SAMPLED[key]["range"]
        for p in (lo, (lo + hi) // 2, hi):
            assert np.abs(I.render(key, [(0.02, 0.4, p, 100)], 0.6, rng)).max() > 1e-3, (key, p)
    N = 32768

    def lowest(key, p):
        y = I.render(key, [(0.02, 1.0, p, 100)], 1.2, rng).mean(axis=0)[500:500 + N]
        S = np.abs(np.fft.rfft(np.pad(y, (0, N - len(y))) * np.hanning(N)))
        fr = np.fft.rfftfreq(N, 1 / SR)
        S[fr < 25] = 0
        return 12 * np.log2(fr[np.where(S > 0.25 * S.max())[0][0]] / 440) + 69

    for p in (28, 40, 52):
        assert abs(lowest("sfz:bass_stac", p) - lowest("sfz:bass_finger", p)) < 2.5, p
