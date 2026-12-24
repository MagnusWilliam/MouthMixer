"""Self-check for BYF SFX v6 "feel" (decodes the written .ogg files, not the arrays in memory).

Per file: length vs the moment's max, peak (no clip), lead silence (> 50 ms fails), LUFS-M vs target.
Per family: each sound vs its siblings (1/3-octave spectrum difference in dB + envelope correlation): a pair under 3 dB
AND over 0.8 correlation would be "the same sound".
Beep check: a plain synth beep = one steady narrow tone with no noise: purity (top-8 bins share of energy) > 0.5 and
spectral flatness < 0.01 and spec 'line' share > 0.8.
Loop: the beam loop's seam (last 30 ms vs first 30 ms RMS, and the sample jump).
Also: the v1-v5 loudness band of the same families, and a spectrogram contact sheet.
Usage: python tools/byf_sfx_v6_check.py
"""
import json
import sys
from itertools import combinations
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import byf_sfx as B  # noqa: E402
import byf_sfx_spec as SP  # noqa: E402

OUT = B.ROOT / "listening" / "boss-your-friends-sfx-v6-feel"


def flatness(y):
    from scipy.signal import welch
    f, p = welch(y, B.SR, nperseg=min(4096, len(y)))
    p = p[(f > 100) & (f < 12000)] + 1e-30
    return float(np.exp(np.log(p).mean()) / p.mean())


def main():
    info = json.loads((OUT / "info.json").read_text())
    ys, fails, rows, items = {}, [], [], []
    for name, d in info.items():
        for r in d["variants"]:
            y = SP.load(OUT / r["file"])
            ys[r["file"]] = (name, y)
            pk = 20 * np.log10(np.abs(y).max())
            lead = np.argmax(np.abs(y) > np.abs(y).max() * B.db(-40)) / B.SR * 1000
            lu = B.lufs_m_max(np.tile(y, 2) if "loop" in name else y)
            m = B.measure(y, 300)
            sp, s = SP.check(y)
            fl = flatness(y)
            beep = m["purity"] > 0.5 and fl < 0.01 and sp["line"] > 0.8
            bad = []
            if len(y) / B.SR > d["max_seconds"] + 0.01:
                bad.append("long")
            if pk > -0.99:
                bad.append("peak")
            if lead > 50:
                bad.append(f"lead {lead:.0f} ms")
            if abs(lu - d["lufs_m_target"]) > 0.6:
                bad.append(f"lufs {lu:.1f}")
            if beep:
                bad.append("BEEP")
            rows.append(f"{r['file']:24s} {len(y) / B.SR:5.2f}s/{d['max_seconds']:<4} pk {pk:6.1f} lead {lead:4.1f}ms "
                        f"LUFS-M {lu:6.1f} ({d['lufs_m_target']}) pur {m['purity']:.2f} flat {fl:.3f} line {sp['line']:.2f} "
                        f"cen {m['centroid_hz']:5d} {' '.join(bad) or 'ok'}")
            fails += [f"{r['file']}: {b}" for b in bad]
            items.append((r["file"][:-4], sp, s))
    print("\n".join(rows))
    # siblings: first take of each sound, within its family
    print("\nsiblings (band diff dB / envelope corr); same = < 3 dB and > 0.8")
    fam = {}
    for name, d in info.items():
        fam.setdefault(d["family"], []).append(name)
    for f, names in fam.items():
        worst = None
        for a, b in combinations(names, 2):
            ya, yb = ys[f"{a}_1.ogg"][1], ys[f"{b}_1.ogg"][1]
            bd, ec = B.band_diff(ya, yb), B.env_corr(ya, yb)
            if worst is None or bd < worst[0]:
                worst = (bd, ec, a, b)
            if bd < 3 and ec > 0.8:
                fails.append(f"same: {a} ~ {b} ({bd:.1f} dB, {ec:.2f})")
        print(f"  {f:8s} closest pair {worst[2]} ~ {worst[3]}: {worst[0]:.1f} dB, corr {worst[1]:.2f}")
    # variants of one sound should differ a little but not be strangers
    for name, d in info.items():
        if len(d["variants"]) > 1:
            vs = [ys[r["file"]][1] for r in d["variants"]]
            bds = [B.band_diff(a, b) for a, b in combinations(vs, 2)]
            print(f"  variants {name}: band diff {min(bds):.1f}-{max(bds):.1f} dB")
    # loop seam
    y = ys["laser_beam_loop_1.ogg"][1]
    w = int(0.03 * B.SR)
    rms = lambda x: np.sqrt((x ** 2).mean())  # noqa: E731
    jump = abs(y[-1] - y[0])
    step = np.median(np.abs(np.diff(y)))
    ratio = 20 * np.log10(rms(y[-w:]) / rms(y[:w]))
    print(f"\nloop seam: end/start RMS {ratio:+.1f} dB, sample jump {jump:.4f} (median step {step:.4f})")
    if abs(ratio) > 3 or jump > 10 * step + 0.01:
        fails.append("loop seam")
    # v1-v5 reference levels
    ref = json.loads((B.ROOT / "listening" / "boss-your-friends-sfx-v4" / "info.json").read_text())
    print("\nv1-v5 reference LUFS-M: " + ", ".join(f"{k} {ref[k]['lufs_m_target']}" for k in
                                                 ("Siren", "Roar", "Telegraph", "Lightning", "UiTick", "UiBack", "UiBuy", "OrbPick", "Pop")))
    SP.sheet(OUT / "spectrograms.png", items)
    print("\nFAILS:" if fails else "\nall checks pass", *fails, sep="\n  ")


if __name__ == "__main__":
    main()
