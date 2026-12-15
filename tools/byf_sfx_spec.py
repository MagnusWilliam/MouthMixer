"""Spectrogram checks for BYF sound effects (v3 options): catches what the user's ear rejected before.

Numbers per file (all on the part within 30 dB of the loudest moment):
  line   share of frames with a narrow tonal peak (> 18 dB over its 1/3-octave neighbourhood, 250 Hz - 9 kHz):
         a whistle, bell, chime or beep. Hits and whooshes should be < 0.25.
  ring   longest run (ms) of one narrow peak at 60-300 Hz: a drum skin or a ringing plate. Punches should be < 90 ms.
  flut   share of envelope energy modulated at 12-60 Hz: a scratch / rattle / 8-bit buzz. Whooshes should be < 0.25.
  slope  semitones per second of the spectral centroid over the loud part (rise > 0, fall < 0).
  cen    spectral centroid, Hz.
Usage: python tools/byf_sfx_spec.py <out.png> <file or folder> ...  (prints one row per file, writes a contact sheet)
"""
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import maximum_filter1d, uniform_filter1d
from scipy.signal import stft

SR = 44100


def load(p):
    import soundfile as sf
    try:
        y, sr = sf.read(str(p), always_2d=True)
    except Exception:
        import librosa
        y, sr = librosa.load(str(p), sr=None, mono=False)
        y = np.atleast_2d(y).T
    y = y.mean(axis=1)
    if sr != SR:
        from scipy.signal import resample_poly
        y = resample_poly(y, SR, sr)
    return y


def check(y):
    f, t, Z = stft(y, SR, nperseg=2048, noverlap=1536)
    P = np.abs(Z) ** 2 + 1e-20
    Pdb = 10 * np.log10(P)
    fe = Pdb.max(axis=0)
    loud = fe > fe.max() - 30
    # narrow-peak detector: a bin far above the median of its 1/3-octave neighbourhood
    band = (f >= 250) & (f <= 9000)
    lines = 0
    for j in np.nonzero(loud)[0]:
        col = Pdb[:, j]
        k = np.argmax(np.where(band, col, -1e9))
        w = max(3, int(f[k] * 0.12 / (f[1] - f[0])))
        nb = col[max(0, k - w): k + w + 1]
        if col[k] - np.median(nb) > 18 and col[k] > fe[j] - 12:
            lines += 1
    line = lines / max(1, loud.sum())
    # low ringing: a stable narrow peak at 60-300 Hz held frame to frame
    lo = (f >= 60) & (f <= 300)
    fl = f[lo]
    run = best = 0
    prev = None
    for j in range(P.shape[1]):
        col = Pdb[lo, j]
        k = int(np.argmax(col))
        tonal = col[k] - np.median(col) > 15 and col[k] > fe.max() - 25
        if tonal and prev is not None and abs(fl[k] - prev) <= 12:
            run += 1
        else:
            run = 0
        prev = fl[k] if tonal else None
        best = max(best, run)
    ring = best * (t[1] - t[0]) * 1000
    # flutter: envelope modulation at 12-60 Hz
    w = int(0.002 * SR)
    e = np.sqrt(np.maximum(uniform_filter1d(y ** 2, w)[::w], 0) + 1e-20)
    sm = uniform_filter1d(e, int(0.04 / 0.002))
    ac = e - sm
    sp = np.abs(np.fft.rfft(ac * np.hanning(len(ac)))) ** 2
    fr = np.fft.rfftfreq(len(ac), 0.002)
    flut = float(sp[(fr >= 12) & (fr <= 60)].sum() / (np.abs(np.fft.rfft(e - e.mean())) ** 2).sum().clip(1e-20))
    # centroid trend
    cen_t = (f[:, None] * P).sum(0) / P.sum(0)
    idx = np.nonzero(loud)[0]
    slope = 0.0
    if len(idx) > 4:
        st = 12 * np.log2(cen_t[idx] / cen_t[idx].mean())
        slope = float(np.polyfit(t[idx], st, 1, w=np.sqrt(P[:, idx].sum(0)))[0])
    cen = float((f[:, None] * P).sum() / P.sum())
    # pitch: the dominant peak (80 Hz - 2 kHz) over the loud frames; build: centroid slope up to the loudest frame
    pitch = build = 0.0
    if len(idx) > 4:
        pb = (f >= 80) & (f <= 2000)
        dom = f[pb][np.argmax(Pdb[pb][:, idx], axis=0)]
        dom = np.exp(np.convolve(np.log(dom), np.ones(5) / 5, mode="same"))
        pitch = float(np.polyfit(t[idx], 12 * np.log2(dom / dom.mean()), 1)[0])
        upto = idx[idx <= int(np.argmax(fe))]
        e_sm = uniform_filter1d(fe, 9)
        upto = idx[idx <= int(np.argmax(e_sm))]
        if len(upto) > 4:
            build = float(np.polyfit(t[upto], 12 * np.log2(cen_t[upto] / cen_t[upto].mean()), 1)[0])
    return {"line": round(line, 2), "ring": int(ring), "flut": round(min(flut, 9.99), 2), "slope": round(slope, 1), "pitch": round(pitch, 1), "build": round(build, 1),
            "cen": int(cen), "sec": round(len(y) / SR, 2)}, (f, t, Pdb)


def sheet(out, items, cols=6):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    rows = (len(items) + cols - 1) // cols
    fig, axs = plt.subplots(rows, cols, figsize=(cols * 2.6, rows * 1.9), squeeze=False)
    for ax in axs.flat:
        ax.axis("off")
    for ax, (name, m, (f, t, Pdb)) in zip(axs.flat, items):
        keep = f <= 12000
        ax.pcolormesh(t, f[keep] / 1000, Pdb[keep], vmin=Pdb.max() - 70, vmax=Pdb.max(), shading="auto", cmap="magma")
        ax.set_title(f"{name}\nln{m['line']} rg{m['ring']} fl{m['flut']} sl{m['slope']} p{m['pitch']} b{m['build']}", fontsize=6)
        ax.axis("on")
        ax.tick_params(labelsize=5)
    fig.tight_layout()
    fig.savefig(out, dpi=70)
    plt.close(fig)


if __name__ == "__main__":
    out = sys.argv[1]
    paths = []
    for a in sys.argv[2:]:
        p = Path(a)
        paths += sorted(p.glob("*.ogg")) + sorted(p.glob("*.mp3")) if p.is_dir() else [p]
    items = []
    for p in paths:
        m, s = check(load(p))
        print(f"{p.stem:26s} " + " ".join(f"{k} {v}" for k, v in m.items()), flush=True)
        items.append((p.stem, m, s))
    sheet(out, items)
