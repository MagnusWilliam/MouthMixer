"""Underscore for "In this anime..." Episode 1 (a 95.75 s comedy Short): the brief in requests/InThisAnime.md, as
corrected twice by the owner on 2026-11-23: (1) plain, low-key music a viewer barely notices: few instruments, simple
harmony, steady and unbusy, no lead lines, no comedy gimmicks, accents soft or left out; (2) silence is a tool: the
music goes out for the twists (the OUTS below) and comes back gently, never with a hit. The moods differ by tempo,
register and instrument only. (The first, colourful version with a hook and fanfares is commit 41becab.)
On the episode clock, written in seconds:
- cue 1 (0.00-15.06) light: C major, 117.65 BPM. Pizzicato basses on 1 and 3, a pizzicato third on 2 and 4
  (C, F, C, G, C, F); the last note is at 10.87; out from 11.8.
- cue 2 (15.06-38.03) heroic: C major, 131.87 BPM (bar 3 on 18.70). Eases in over 1.2 s: the same pulse with two soft
  horns holding the chords; at 18.70 the horns step up to a fuller C chord; out 33.8-35.3; an open chord (C G D) on low
  strings fades in under the whisper.
- cue 3 (38.03-46.30) deflated: out until 41.3, then two held chords on violas and cellos (A minor, F), fading in.
- cue 4 (46.30-71.80) menacing: C minor, 71.11 BPM (bar 1 on 48.06, bar 7 on 68.31). A low swell, a timpani and
  low-string downbeat on 48.06, a cello drone with a slow tuba line (C, Ab, G, C) over a soft timpani and bass pulse,
  tremolo strings growing from 64.7 and stopping dead at 68.31, out to 69.90, the pulse again, cut off at 71.80.
- silence 71.80-80.70 (digital zero; 71.80-78.70 is the brief's, the rest is "Bless me").
- cue 5 (78.70-85.24) a small win: C major. Three warm brass chords (C, F, C) from 80.74, fading by 84.0.
- cue 6 (85.24-95.75) sheepish: out until 88.8, then two held chords (C, F) on cellos and a low clarinet, fading in
  over 1.5 s and gone by 93.3. Nothing under the last line; no button.
Every sound is MouthMixer's own engine (arrange/instruments.py, the SFZ player; General MIDI timpani and tremolo
strings from GeneralUser GS): no samples of, or quotes from, existing music.
Writes listening/in-this-anime-ep1/: ep1_music_full.wav (48 kHz, 95.75 s), cue1..cue6.wav, info.json, NOTES.md, and
alternates/ep1_music_full_bare.wav (no accent at 18.70, no trumpet on top in cue 5).
Usage: python tools/in_this_anime_music.py [--check]     (--check only measures the files already written)
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.signal import butter, resample_poly, sosfilt, sosfiltfilt

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cozy_music as C  # noqa: E402

from mouthmixer.app import blocks as B  # noqa: E402
from mouthmixer.arrange import critic  # noqa: E402
from mouthmixer.arrange import instruments as I  # noqa: E402
from mouthmixer.arrange import render as R  # noqa: E402
from mouthmixer.arrange.arranger import Track  # noqa: E402
from mouthmixer.studio import refkit as K  # noqa: E402

SR = C.SR            # the engine renders at 44.1 kHz
OUT_SR = 48000       # the video wants 48 kHz
TOTAL = 95.75
OUT = Path(__file__).resolve().parents[1] / "listening" / "in-this-anime-ep1"
CUES = [(0.00, 15.06), (15.06, 38.03), (38.03, 46.30), (46.30, 71.80), (78.70, 85.24), (85.24, 95.75)]
SILENCE = (71.80, 78.70)
HITS = {"I am here! (soft horn accent)": 18.70, "villain lands (downbeat)": 48.06, "first brass chord": 80.74}
TARGET_LUFS = -20.0
CUE_LUFS = [-20.5, -20.5, -21.5, -19.5, -20.5, -22.0]   # before the overall level; all within 2.5 LU
CEILING_DB = -3.6
# how long each instrument takes to reach half of its peak (measured on one note): its notes start this much early
LAT = {"sfz:basses_pizz": .015, "sfz:celli_pizz": .02, "sfz:trumpet_stac": .01, "sfz:trumpet": .01, "sfz:trumpet_ff": .06,
       "sfz:trombone": .03, "sfz:horn": .11, "sfz:tuba": .08, "sfz:tuba_stac": .04, "sfz:clarinet": .035,
       "sfz:cellos": .04, "sfz:bassoon_stac": .035, "sfz:cellos_spic": .035, "sfz:violins_spic": .09,
       "sfz:violas": .09, "gm:timpani": .007}


# ---- the one line in the piece, low and slow under the villain: (beat, length, pitch)
LOW_LINE = [(0, 7.5, 36), (8, 3.5, 44), (12, 3.5, 43), (16, 3.5, 36)]   # C . | Ab | G | C


def grid(t0, spb, notes, vel=90, shift=0):
    """(beat, length, pitch[, vel]) on a beat grid -> (seconds on the episode clock, seconds, pitch, vel)."""
    return [(t0 + n[0] * spb, n[1] * spb, n[2] + shift, n[3] if len(n) > 3 else vel) for n in notes]


def chord(t, l, ps, v):
    return [(t, l, p, v) for p in ps]


def roll(t0, t1, pitch, v0, v1, step):
    n = max(2, int(round((t1 - t0) / step)))
    return [(t0 + (t1 - t0) * k / n, step * .9, pitch, int(v0 + (v1 - v0) * (k / (n - 1)) ** 1.5)) for k in range(n)]


def ramp(t0, t1, g0=0.0, g1=1.0, power=2.0):
    """A level curve for a part: g0 before t0, g1 after t1 (episode seconds)."""
    return lambda t: g0 + (g1 - g0) * np.clip((t - t0) / (t1 - t0), 0, 1) ** power


ROOT = {"C": (48, 43), "F": (41, 48), "G": (43, 50)}     # bass on 1, on 3
THIRD = {"C": (52, 55), "F": (53, 57), "G": (55, 59)}    # the pizzicato pair on 2 and 4
PAD = {"C": (48, 55, 60, 64), "F": (48, 53, 57, 60), "G": (47, 55, 59, 62)}


def pulse(bars, vel=84, last_half=True):
    """The plain pulse the light cues share: (bass notes, off-beat pairs) in beats."""
    bass, off = [], []
    for i, c in enumerate(bars):
        o = i * 4
        half = last_half or i < len(bars) - 1
        bass += [(o, .6, ROOT[c][0], vel)] + ([(o + 2, .6, ROOT[c][1], vel - 10)] if half else [])
        off += [(o + k, .4, p, vel - 24) for k in ((1, 3) if half else (1,)) for p in THIRD[c]]
    return bass, off


# ---- the cues: each a list of segments (start, end, fade-in s, fade-out s, parts); a part is
# (instrument, notes on the episode clock, gain dB[, level curve]); a segment is silent outside start..end
def cue1(bare):
    t0, s = 0.16, 0.51
    bass, off = pulse(["C", "F", "C", "G", "C", "F"], last_half=False)   # the last note is at 10.87
    parts = [("sfz:basses_pizz", grid(t0, s, bass), -9), ("sfz:celli_pizz", grid(t0, s, off), -5)]
    return [(0.0, 11.80, 0, .5, parts)]


def cue2(bare):
    t0, s = 15.06, 0.455                     # bar 3 (beat 8) = 18.70
    bars = ["C", "G", "C", "F", "C", "F", "C", "G", "C", "G"]
    bass, off = pulse(bars, vel=80, last_half=False)   # the last note is at 31.90
    horns = [(i * 4, 3.7, p, 58) for i, c in enumerate(bars[:9]) if i != 2 for p in PAD[c][1:3]]
    stab = t0 + 8 * s
    groove = [("sfz:basses_pizz", grid(t0, s, bass), -10), ("sfz:celli_pizz", grid(t0, s, off), -9),
              ("sfz:horn", grid(t0, s, horns), -17)]
    if bare:
        groove += [("sfz:horn", chord(stab, 3.7 * s, PAD["C"][1:3], 58), -17)]
    else:   # "I am here!": the same horns, fuller and a little louder, with a trombone under them
        groove += [("sfz:horn", chord(stab, 3.7 * s, (48, 55, 60, 64), 84), -12, ramp(stab + .8, stab + 1.6, 1, .5, 1)),
                   ("sfz:trombone", chord(stab, 2 * s, (48,), 80), -15)]
    held = [("sfz:cellos", chord(35.30, 2.2, (48, 55), 56), -21), ("sfz:violas", [(35.30, 2.2, 62, 52)], -25)]
    return [(15.06, 33.80, 1.2, .6, groove), (35.30, 38.00, 1.0, .6, held)]


def cue3(bare):
    parts = [("sfz:cellos", chord(41.30, 2.35, (45, 52), 58) + chord(43.70, 2.3, (41, 48), 52), -7),
             ("sfz:violas", chord(41.30, 2.35, (57, 60), 52) + chord(43.70, 2.3, (57, 60), 46), -12)]
    return [(41.30, 46.30, 1.5, .9, parts)]


def cue4(bare):
    hit, s = 48.06, 0.84375                  # bar 7 (beat 24) = 68.31
    g = lambda notes, **k: grid(hit, s, notes, **k)  # noqa: E731
    timp, bass = [], []
    for bar in range(1, 5):
        o = bar * 4
        timp += [(o, .6, 48, 72), (o + 2, .6, 43, 60)]
        bass += [(o + k, .5, 36, 84 if k == 0 else 68) for k in (0, 2)]
    a = [
        ("sfz:cellos", chord(46.30, 1.7, (36, 43), 80), -9, ramp(46.30, 47.95)),
        ("gm:timpani", [(hit, 1.2, 48, 110), (hit, 1.2, 43, 100)] + g(timp), -7),
        ("sfz:cellos", chord(hit, 20 * s, (36, 43), 74), -12, ramp(hit + 1.5, hit + 4, 1, .45, 1)),
        ("sfz:tuba", g(LOW_LINE, vel=84), -10, ramp(hit + 1.5, hit + 4, 1, .5, 1)),
        ("sfz:trombone", g(LOW_LINE[:1], vel=90, shift=12), -14, ramp(hit + 1.5, hit + 4, 1, 0, 1)),
        ("sfz:basses_pizz", g(bass) + [(hit, .8, 36, 104)], -9), ("sfz:celli_pizz", g(bass, shift=12), -13),
        ("gm:tremolo_strings", chord(64.70, 3.7, (43, 48, 55), 90), -9, ramp(64.70, 68.2, .08, 1)),
        ("sfz:cellos", chord(64.935, 3.5, (36, 43), 90), -10, ramp(64.935, 68.2, .3, 1)),
        ("gm:timpani", roll(66.6, 68.30, 43, 30, 92, .09), -12)]
    c = [("gm:timpani", [(69.90, .6, 48, 56), (69.90 + 2 * s, .6, 43, 60)], -15),
         ("sfz:basses_pizz", [(69.90, .5, 36, 66), (69.90 + 2 * s, .5, 36, 72)], -14),
         ("sfz:celli_pizz", [(69.90, .5, 48, 66), (69.90 + 2 * s, .5, 48, 72)], -17),
         ("sfz:cellos", chord(69.95, 2.1, (36, 43), 70), -15, ramp(69.95, 71.2, .2, 1))]
    return [(46.30, 68.31, .01, .006, a), (69.90, 71.796, 0, .008, c)]


def cue5(bare):
    hit, s = 80.74 + .05, 60 / 132      # played this softly the horns speak about 50 ms sooner than measured
    seq = [(0, 2, "C"), (2, 2, "F"), (4, 4.4, "C")]
    ch = lambda ps, vel: [(hit + b * s, l * s, p, vel) for b, l, n in seq for p in ps(n)]  # noqa: E731
    parts = [("sfz:horn", ch(lambda n: PAD[n][1:], 80), -8), ("sfz:trombone", ch(lambda n: PAD[n][:1], 76), -11)]
    if not bare:
        parts += [("sfz:trumpet", [(hit, 2 * s, 67, 58), (hit + 2 * s, 2 * s, 69, 58), (hit + 4 * s, 4.2 * s, 72, 60)], -18)]
    return [(80.60, 83.96, .002, 1.0, parts)]


def cue6(bare):
    parts = [("sfz:cellos", chord(88.80, 2.2, (48, 55), 54) + chord(91.00, 1.9, (48, 53), 48), -8),
             ("sfz:clarinet", [(88.80, 2.15, 52, 50), (91.00, 1.9, 53, 44)], -15)]
    return [(88.80, 93.30, 1.5, .7, parts)]


CUE_FN = [cue1, cue2, cue3, cue4, cue5, cue6]
META = [  # name, bpm, key, what it is
    ("Light", 117.65, "C major", "Pizzicato basses on 1 and 3 and a pizzicato third on 2 and 4 (C, F, C, G, C, F); the last "
     "note is at 10.87 and the cue is silent from 11.80. No accents at 2.2 or 7.3."),
    ("Heroic", 131.87, "C major", "Fades in over 1.2 s: the same pulse with two soft horns holding each chord; at 18.70 the "
     "horns step up to a fuller C chord with a trombone, then settle; the last note is at 31.90 and it is silent "
     "33.80-35.30; an open chord (C G D) on cellos and violas fades in from 35.30 and is gone by 38.00."),
    ("Deflated", 60.0, "A minor", "Silent until 41.30; two held chords on cellos and violas (A minor, then F at 43.70) "
     "fading in over 1.5 s and out from 45.4. No pulse (the tempo is nominal)."),
    ("Menacing", 71.11, "C minor", "A low cello swell from 46.30, a timpani and low-string downbeat on 48.06, a cello drone "
     "(C G) with a slow tuba line (C, Ab, G, C) over a timpani and pizzicato pulse on 1 and 3, tremolo strings and a soft "
     "timpani roll growing from 64.7, a dead stop at 68.31, silence, the pulse again softly from 69.90, cut at 71.80."),
    ("A small win", 132.0, "C major", "Silent to 80.60; three warm chords (C, F, C) on horns and trombone with a soft trumpet "
     "on top, on 80.74, 81.65 and 82.56, fading out by 83.96. No drums."),
    ("Sheepish", 60.0, "C major", "Silent until 88.80; two held chords on cellos with a low clarinet (C, then F over C at "
     "91.00) fading in over 1.5 s and out by 93.30; silent under the last line. No pulse (the tempo is nominal).")]
OUTS = [(11.80, 15.06), (33.80, 35.30), (38.00, 41.30), (68.31, 69.90), (71.80, 80.60), (83.96, 88.80), (93.30, 95.75)]


# ---- rendering
def render_part(inst, notes, total):
    """One part on a private clock (notes in seconds) -> (2, n) float32 at SR."""
    rng = np.random.default_rng(11)
    if not notes:
        return np.zeros((2, int(total * SR)), np.float32)
    if callable(inst):
        y = inst(notes, total)
    elif inst.startswith("ekey:"):
        import soundfile as sf

        y = np.zeros((2, int(total * SR)), np.float32)
        for t, l, p, v in notes:
            smp, _ = sf.read(B.render_sample(inst, int(p), 110 if v >= 88 else 64))
            smp = smp.T.astype(np.float32)
            n = min(smp.shape[1], int((l + .25) * SR))
            env = np.ones(n, np.float32)
            cut = int(l * SR)
            if cut < n:
                env[cut:] = np.linspace(1, 0, n - cut)
            i = int(t * SR)
            y[:, i:i + n] += smp[:, :n] * env * (v / 110)
    elif inst.startswith("gm:"):
        y = R.render_track(Track(inst, "lead", inst[3:], list(notes)), 60, total, rng)   # 60 BPM: beats are seconds
    else:
        y = I.render(K.register(inst), list(notes), total, rng)
    y = np.asarray(y, np.float32)
    if y.ndim == 1:
        y = np.stack([y, y])
    out = np.zeros((2, int(total * SR)), np.float32)
    n = min(out.shape[1], y.shape[1])
    out[:, :n] = y[:, :n]
    return out


def render_cue(i, sparse=False):
    """The cue as (2, n) at SR, its first sample on the cue's In time, silent where its segments are."""
    c0, c1 = CUES[i]
    n = int(round((c1 - c0) * SR))
    out = np.zeros((2, n), np.float32)
    pad, tail = 0.5, 3.0
    for s0, s1, fin, fout, parts in CUE_FN[i](sparse):
        total = (s1 - s0) + pad + tail
        mix = np.zeros((2, int(total * SR)), np.float32)
        t = np.arange(mix.shape[1]) / SR + s0 - pad          # the episode clock of each sample
        for part in parts:
            inst, notes, gain = part[:3]
            name = inst if isinstance(inst, str) else inst.__name__
            ns = [(st - s0 + pad - LAT.get(name, 0.0), l, p, v) for st, l, p, v in notes]
            y = render_part(inst, ns, total)
            pk = np.abs(y).max() or 1.0
            y = y / pk * 10 ** (gain / 20) * 0.5
            if len(part) > 3:
                y = y * part[3](t).astype(np.float32)
            mix += y
        env = np.ones(mix.shape[1], np.float32)
        env[t < s0] = 0
        env[t >= s1] = 0
        if fin:
            k = (t >= s0) & (t < s0 + fin)
            env[k] = (t[k] - s0) / fin
        if fout:
            k = (t >= s1 - fout) & (t < s1)
            env[k] = ((s1 - t[k]) / fout) ** 2
        mix *= env
        a = int(round((s0 - c0) * SR)) - int(round(pad * SR))
        lo, hi = max(0, a), min(n, a + mix.shape[1])
        out[:, lo:hi] += mix[:, lo - a:hi - a]
    return out


def lufs(y, sr=SR):
    import pyloudnorm as pyln

    return float(pyln.Meter(sr).integrated_loudness(np.ascontiguousarray(y.T, dtype=np.float64)))


def mono_lows(y, hz=120):
    """X9: below about 120 Hz both channels carry the same signal."""
    sos = butter(4, hz, "lowpass", fs=SR, output="sos")
    low = sosfiltfilt(sos, y, axis=1)
    return (y - low + low.mean(axis=0, keepdims=True)).astype(np.float32)


def true_peak_db(y, sr):
    up = resample_poly(y, 4, 1, axis=1)
    return float(20 * np.log10(max(np.abs(up).max(), np.abs(y).max()) + 1e-12))


def master(cues):
    """Each cue to its loudness, all laid on the episode clock, the whole to TARGET_LUFS under the peak ceiling,
    resampled to 48 kHz, and the silences set to exact zero (the resampler's filter would ring into them)."""
    full = np.zeros((2, int(round(TOTAL * SR))), np.float32)
    for (c0, c1), y, tgt in zip(CUES, cues, CUE_LUFS):
        y = mono_lows(y) * 10 ** ((tgt - lufs(y)) / 20)
        a = int(round(c0 * SR))
        full[:, a:a + y.shape[1]] += y[:, :full.shape[1] - a]
    gain, ceil = 1.0, CEILING_DB
    for _ in range(6):
        over = db(np.abs(full * gain).max()) - ceil
        x = R.limit(full * gain, ceiling_db=ceil)
        y = resample_poly(x.astype(np.float64), 160, 147, axis=1)
        n = int(round(TOTAL * OUT_SR))
        y = np.pad(y, ((0, 0), (0, max(0, n - y.shape[1]))))[:, :n]
        err = TARGET_LUFS - lufs(y, OUT_SR)
        tp = true_peak_db(y, OUT_SR)
        if abs(err) < 0.05 and tp < -3.05:
            break
        gain *= 10 ** (err / 20)
        if tp >= -3.05:
            ceil -= tp + 3.2
    t = np.arange(y.shape[1]) / OUT_SR
    keep = np.zeros(y.shape[1], bool)
    for i in range(len(CUES)):
        for s0, s1, *_ in CUE_FN[i](False):
            keep |= (t >= s0) & (t < s1)
    y[:, ~keep] = 0.0
    f = int(.03 * OUT_SR)
    y[:, -f:] *= np.linspace(1, 0, f) ** .5     # the button rings to the last frame, then the file ends clean
    print("limiter: the loudest peak was turned down by", round(max(0.0, over), 1), "dB", flush=True)
    return y.astype(np.float32)


def write_wav(y, path):
    import soundfile as sf

    tmp = path.with_name("." + path.stem + ".tmp.wav")   # OneDrive or a player never sees a half-written file
    sf.write(str(tmp), np.ascontiguousarray(y.T), OUT_SR, subtype="PCM_24")
    tmp.replace(path)


# ---- checks, all on the written 48 kHz files
def level_curve(y, sr, win=.004):
    """Peak level in 4 ms windows every 1 ms: (times, level)."""
    m = np.abs(y).max(axis=0)
    hop, w = sr // 1000, int(win * sr)
    k = (len(m) - w) // hop
    idx = np.arange(k)[:, None] * hop + np.arange(w)[None, :]
    return np.arange(k) * hop / sr + win / 2, m[idx].max(axis=1)


def onset(t, lv, target, pre=(-.30, -.06), look=.12):
    """Where the level first climbs halfway from what came before (its 90th percentile) to the peak just after."""
    before = np.percentile(lv[(t >= target + pre[0]) & (t < target + pre[1])], 90)
    k = (t >= target - look) & (t <= target + look)
    peak = lv[k].max()
    thr = before + .5 * (peak - before)
    above = np.nonzero(k & (lv >= thr))[0]
    return float(t[above[0]]), float(20 * np.log10(peak / (before + 1e-9)))


def db(x):
    return float(20 * np.log10(x + 1e-12))


def band_share(y, sr, lo=300, hi=3000):
    """The share of the energy between lo and hi, in dB relative to the whole signal."""
    sos = butter(4, [lo, hi], "bandpass", fs=sr, output="sos")
    return float(10 * np.log10((sosfilt(sos, y, axis=1) ** 2).sum() / ((y ** 2).sum() + 1e-20) + 1e-20))


def check(folder=OUT, name="ep1_music_full.wav"):
    import soundfile as sf

    y, sr = sf.read(str(folder / name), always_2d=True)
    y = y.T
    t, lv = level_curve(y, sr)
    seg = lambda a, b: y[:, int(round(a * sr)):int(round(b * sr))]  # noqa: E731
    rep = {"file": name, "sample_rate": sr, "samples": int(y.shape[1]), "seconds": y.shape[1] / sr,
           "lufs": round(lufs(y, sr), 2), "true_peak_db": round(true_peak_db(y, sr), 2),
           "silence_71.80_78.70_peak_db": round(db(np.abs(seg(*SILENCE)).max()), 1),
           "outs_peak_db": {f"{a:.2f}-{b:.2f}": round(db(np.abs(seg(a, b)).max()), 1) for a, b in OUTS}}
    hits = {}
    for label, target in HITS.items():
        at, rise = onset(t, lv, target)
        hits[label] = {"target": target, "measured": round(at, 4), "error_ms": round((at - target) * 1000, 1),
                       "rise_db": round(rise, 1)}
    # the dead stop at 68.31, measured on the whole mix and on the band above 2 kHz (the snare roll and violins)
    th, lh = level_curve(sosfilt(butter(4, 2000, "highpass", fs=sr, output="sos"), y, axis=1), sr)
    k = (th >= 67.8) & (th < 68.31 + .15)
    hf_last = th[np.nonzero(k & (lh > np.percentile(lh[(th >= 67.9) & (th < 68.25)], 90) * 10 ** (-12 / 20)))[0][-1]]
    loud = np.percentile(lv[(t >= 67.9) & (t < 68.25)], 50)      # the build's usual level in its last third of a second
    k = (t >= 67.8) & (t < 68.31 + .15)
    last = t[np.nonzero(k & (lv > loud * 10 ** (-6 / 20)))[0][-1]]  # the last moment within 6 dB of it
    hits["almost-sneeze stop"] = {"target": 68.31, "measured": round(float(last), 4),
                                  "error_ms": round((float(last) - 68.31) * 1000, 1),
                                  "level_100ms_after_db": round(db(lv[(t >= 68.41) & (t < 68.46)].max()) - db(loud), 1),
                                  "last_snare_or_string_hit": round(float(hf_last), 4)}
    # the out at 71.80: the last sample above -70 dBFS
    m = np.abs(y).max(axis=0)
    idx = np.nonzero(m[:int(78.0 * sr)] > 10 ** (-70 / 20))[0][-1]
    hits["hard out"] = {"target": 71.80, "measured": round(idx / sr, 4), "error_ms": round((idx / sr - 71.80) * 1000, 1),
                        "level_last_50ms_db": round(db(np.abs(seg(71.74, 71.79)).max()), 1)}
    rep["hits"] = hits
    rep["cues"] = [{"cue": i + 1, "lufs": round(lufs(seg(a, b), sr), 2), "peak_db": round(db(np.abs(seg(a, b)).max()), 1),
                    "band_300_3000_db": round(band_share(seg(a, b), sr), 1),
                    "above_200hz_db": round(band_share(seg(a, b), sr, 200, 16000), 1)} for i, (a, b) in enumerate(CUES)]
    ls = [c["lufs"] for c in rep["cues"]]
    rep["cue_lufs_spread"] = round(max(ls) - min(ls), 2)
    rep["cue5_doorbell_clear_from"] = round(float(np.nonzero(m[:int(85.0 * sr)] > 10 ** (-70 / 20))[0][-1]) / sr, 3)
    rep["last_sound"] = round(float(np.nonzero(m > 10 ** (-70 / 20))[0][-1]) / sr, 3)
    return rep


def melody_report():
    """The only line in the piece is the tuba's four long notes: the critic's melody rules on it, for the record."""
    return {"low_line": critic.melody_rules([(b, l, p, 90) for b, l, p in LOW_LINE])}


NOTES = """# "In this anime..." Episode 1 underscore, plain version (made {date} with tools/in_this_anime_music.py)

**Nobody has listened to this yet.** It was written and checked by numbers only (loudness, peaks, onsets, spectra).

**Style:** plain background underscore after the owner's two corrections (not overpowering, quirky or the main thing;
and the music goes out for the twists and comes back gently). Low strings, a little soft brass, timpani and one clarinet:
pizzicato basses and cellos keep a steady pulse for the light opening, two soft horns warm it for the hero, held
violas and cellos for the walk home, a cello drone with tuba and timpani for the villain, three brass chords for the
win, cellos and a low clarinet for the ending. Harmony is C, F and G (A minor and F in cue 3, C minor in cue 4). There
is no melody anywhere: the moods differ by tempo, register and instrument only.

**Music is out (digital zero) at:** {outs}.
Returns: cue 2 fades in over 1.2 s, the chord under the whisper over 1.0 s, cue 3 and cue 6 over 1.5 s, the restart at
69.90 is two soft bass notes under a swelling cello, and the brass at 80.74 are horns with a slow attack and no drums.

**Toned down or left out from the brief:**
- Left out: the sly hook (with its slow version in cue 3 and its return at the end), the accents at 2.2 and 7.3, the
  sad-trombone moment at 11.8, the glitter sting at 33.3 (it would ring into the 33.8 out), the calendar ticking run,
  the deflating fall at 68.3, the kazoo / toy piano / muted trumpet, the closing button, every snare roll and cymbal.
- Toned down: "I am here!" (18.70) is a fuller horn chord, not a brass stab; the villain's entrance (48.06) is timpani
  and low strings, no organ or brass blast; the build to 68.31 is tremolo strings swelling, no rising run; the victory
  fanfare (80.74) is three warm chords.
- Shortened by the outs: cue 3 scores only 41.3-46.3 and cue 6 only 88.8-93.3 (two held chords each).
- Kept as asked: the dead stop at 68.31, the restart at 69.90, the hard out at 71.80, the silence to 78.70 and under
  "Bless me", clear of the doorbell by 84.0.

**Alternate:** `alternates/ep1_music_full_bare.wav` (same timings and levels) also drops the accent at 18.70 and the
trumpet on top in cue 5. The first, colourful version (hook, fanfares, comedy touches) is no longer in this folder; it
can be re-rendered from commit 41becab of tools/in_this_anime_music.py.

**Could not do / know:** no listening test; hits and outs are placed from the timestamps given, not checked against
the picture. Cue 4 is mostly below 300 Hz, so on a phone speaker it reads quieter than the rest. The whole file is
levelled to -20 LUFS as the contract says, which makes this sparse music fairly present while it plays: the video mix
may want its music bus lower than for a busier track.

{table}
"""


def main():
    import datetime

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "alternates").mkdir(exist_ok=True)
    if "--check" not in sys.argv:
        for sparse, path in ((False, OUT / "ep1_music_full.wav"), (True, OUT / "alternates" / "ep1_music_full_bare.wav")):
            cues = []
            for i in range(len(CUES)):
                cues.append(render_cue(i, sparse))
                print("rendered cue", i + 1, "bare" if sparse else "", flush=True)
            y = master(cues)
            write_wav(y, path)
            if not sparse:
                for i, (a, b) in enumerate(CUES):
                    write_wav(y[:, int(round(a * OUT_SR)):int(round(b * OUT_SR))], OUT / f"cue{i + 1}.wav")
    rep = check()
    alt = check(OUT / "alternates", "ep1_music_full_bare.wav")
    info = {"title": "In this anime... Episode 1 underscore", "file": "ep1_music_full.wav", "sample_rate": OUT_SR,
            "seconds": TOTAL, "listened_to": False,
            "cues": [{"file": f"cue{i + 1}.wav", "name": META[i][0], "start": a, "end": b, "bpm": META[i][1], "key": META[i][2],
                      "lufs": rep["cues"][i]["lufs"], "peak_db": rep["cues"][i]["peak_db"],
                      "band_300_3000_db": rep["cues"][i]["band_300_3000_db"], "desc": META[i][3]}
                     for i, (a, b) in enumerate(CUES)],
            "silence": {"start": SILENCE[0], "end": SILENCE[1]}, "checks": rep, "alternate_checks": alt,
            "critic_melody_rules": melody_report(),
            "outs": [{"start": a, "end": b} for a, b in OUTS],
            "credits": "Sounds: VSCO-2 CE (Versilian Studios, CC0); Sonatina Symphonic Orchestra (CC Sampling Plus); "
                       "FreePats Clarinet (CC0); GeneralUser GS (S. Christian Collins)."}
    (OUT / "info.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    rows = ["| Check | Result |", "|---|---|",
            f"| Length | {rep['samples']} samples at {rep['sample_rate']} Hz = {rep['seconds']:.3f} s |",
            f"| Loudness | {rep['lufs']} LUFS integrated, true peak {rep['true_peak_db']} dBFS |",
            f"| Silence 71.80-78.70 | peak {rep['silence_71.80_78.70_peak_db']} dBFS (digital zero) |",
            f"| Loudest sample in any out | {max(rep['outs_peak_db'].values())} dBFS |"]
    rows += [f"| {k} ({v['target']}) | {v['measured']} s ({v['error_ms']:+} ms) |" for k, v in rep["hits"].items()]
    rows += [f"| Cue {c['cue']} | {c['lufs']} LUFS, 300-3000 Hz share {c['band_300_3000_db']} dB |" for c in rep["cues"]]
    rows += [f"| Cue loudness spread | {rep['cue_lufs_spread']} LU |"]
    (OUT / "NOTES.md").write_text(NOTES.format(date=datetime.date.today().isoformat(), table="\n".join(rows),
                                                 outs=", ".join(f"{a:.2f}-{b:.2f}" for a, b in OUTS)), encoding="utf-8")
    print(json.dumps({"main": rep, "bare": alt, "melody": info["critic_melody_rules"]}, indent=1))


if __name__ == "__main__":
    main()
