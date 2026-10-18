"""A first dissection report for a reference already run through tools/dissect.sh: tempo (checked against the snare's
backbeat, which caught Pull the Trigger's 146-not-97.5), the bar line (crash accents + the fills before them), each drum's
16-step pattern with levels and push, swing, the YourMT3+ instrument census, the 53-stem inventory, and each stem's level
per 8-bar block (where parts come in and drop out). Writes ~/MouthMixer/analysis/<slug>/quick.json and
listening/<slug>/first_look.html.
Usage: python tools/quick_dissect.py <slug> "<title>"
"""
import json
import sys
from collections import Counter
from pathlib import Path

import librosa
import numpy as np

from mouthmixer.reference.analyse import SR, load

slug, title = sys.argv[1], sys.argv[2]
D = Path.home() / "MouthMixer/analysis" / slug
M = next(p for p in (D / "mega_full").glob("*") if p.is_dir())
OUT = Path(__file__).resolve().parents[1] / "listening" / slug
OUT.mkdir(parents=True, exist_ok=True)
mix = load(D / "in" / "mix.wav")
dur = mix.shape[1] / SR
files = {p.stem.split("_(")[1].split(")")[0].lower(): p for p in (D / "drumsep").glob("*.wav")}


def hits(x):
    env = librosa.onset.onset_strength(y=x, sr=SR, hop_length=256)
    on = librosa.onset.onset_detect(onset_envelope=env, sr=SR, hop_length=256, units="time", delta=0.08)
    lv = np.array([20 * np.log10(np.sqrt(np.mean(x[int(t * SR):int(t * SR) + 2205] ** 2)) + 1e-9) for t in on])
    keep = lv > (np.percentile(lv, 90) - 38 if len(lv) else 0)
    return on[keep], lv[keep]


H = {k: hits(load(p).mean(axis=0)) for k, p in files.items()}
# ---- tempo: the tracker's candidates, then which one the loud snare locks to (two-beat cycle)
d = load(D / "stems_sw" / "drums.wav").mean(axis=0)
oenv = librosa.onset.onset_strength(y=d, sr=SR, hop_length=512)
tg = librosa.feature.tempogram(onset_envelope=oenv, sr=SR, hop_length=512).mean(axis=1)
bpms = librosa.tempo_frequencies(len(tg), sr=SR, hop_length=512)
cands = []
for i in np.argsort(tg)[::-1]:
    if 60 < bpms[i] < 220 and all(abs(bpms[i] - c) > 4 for c in cands):
        cands.append(float(bpms[i]))
    if len(cands) == 4:
        break
sn_t, sn_l = H.get("snare", (np.array([]), np.array([])))
loud = sn_t[sn_l > np.percentile(sn_l, 90) - 8] if len(sn_l) else sn_t
lock = lambda t, p: float(np.abs(np.mean(np.exp(2j * np.pi * t / p)))) if len(t) else 0.0
scored = []
for c in cands:
    grid = np.arange(c - 3, c + 3, 0.02)
    best = max((lock(loud, 2 * 60 / b), b) for b in grid)
    scored.append((best[0], best[1]))
lockv, BPM = max(scored)
BEAT = 60 / BPM
ph = np.angle(np.mean(np.exp(2j * np.pi * loud / BEAT))) / (2 * np.pi) if len(loud) else 0.0
t0 = (ph % 1) * BEAT
# ---- the bar line: loud crashes (section starts) by beat position; fills land on the beat before
crash_t, crash_l = H.get("crash", (np.array([]), np.array([])))
top = crash_t[crash_l >= np.percentile(crash_l, 97)] if len(crash_l) else crash_t
bpos = np.bincount(np.round((top - t0) / BEAT).astype(int) % 4, minlength=4) if len(top) else np.ones(4)
down = int(np.argmax(bpos))
t1 = t0 + down * BEAT
# ---- swing: where the hats' off-beat 8ths land
hh_t = H.get("hh", (np.array([]),))[0]
fr = ((hh_t - t1) / BEAT) % 1
swing8 = float(np.median(fr[(fr > 0.3) & (fr < 0.85)])) if len(fr) else 0.5
# ---- each piece's 16-step pattern (x = most bars, g = some), level under its loud hits, push
pats = {}
nbars = (dur - t1) / (4 * BEAT)
for k, (t, l) in H.items():
    if not len(t):
        continue
    pos = (t - t1) / BEAT
    st = np.round(pos * 4).astype(int) % 16
    dev = (pos * 4 - np.round(pos * 4)) / 4 * BEAT * 1000
    ref = np.percentile(l, 90)
    cnt = np.bincount(st, minlength=16) / max(1, nbars)
    pat = "".join("x" if c > 0.5 else ("g" if c > 0.15 else ".") for c in cnt)
    lvl = {int(s): round(float(np.median(l[st == s]) - ref), 1) for s in range(16) if cnt[s] > 0.15}
    pats[k] = {"pattern": pat, "level_db_by_step": lvl, "push_ms": round(float(np.median(dev)), 1)}
# ---- census + inventory + arrangement map (8-bar blocks)
census = json.load(open(D / "ymt3" / "mix.json")) if (D / "ymt3" / "mix.json").exists() else {}
GM = {"0": "acoustic piano", "2": "electric piano", "16": "organ", "24": "guitar (clean)", "30": "guitar (distorted)",
      "33": "bass", "48": "strings", "56": "trumpet", "57": "trombone", "61": "brass", "65": "sax", "72": "flute family",
      "80": "synth lead", "88": "synth pad", "100": "voice", "128": "drums"}
cen = sorted(((GM.get(k, f"program {k}"), len(v)) for k, v in census.items()), key=lambda kv: -kv[1])
ref = np.sqrt(np.mean(mix ** 2))
inv = []
for p in sorted(M.glob("*.wav")):
    x = load(p).mean(axis=0)
    r = 20 * np.log10(np.sqrt(np.mean(x ** 2)) / ref + 1e-12)
    if r > -30:
        inv.append((p.stem, round(float(r), 1), x))
inv.sort(key=lambda t: -t[1])
blocks = [(b, t1 + b * 4 * BEAT, t1 + (b + 8) * 4 * BEAT) for b in range(0, int(nbars), 8)]
amap = {n: [round(float(20 * np.log10(np.sqrt(np.mean(x[int(a * SR):int(min(e, dur) * SR)] ** 2)) / ref + 1e-9)), 0)
            for _, a, e in blocks] for n, _, x in inv[:14]}
q = {"bpm": round(BPM, 2), "tempo_candidates": [round(c, 1) for c in cands], "snare_lock": round(lockv, 2),
     "downbeat_s": round(float(t1), 3), "swing8": round(swing8, 3), "drums": pats, "census": cen,
     "inventory": [(n, r) for n, r, _ in inv], "blocks": [b for b, _, _ in blocks], "arrangement_db": amap}
(D / "quick.json").write_text(json.dumps(q, indent=1))
# ---- the page
css = (Path(__file__).resolve().parents[1] / "listening" / "color-your-night" / "report.html").read_text(encoding="utf-8")
head = "\n".join(css.splitlines()[:23]).replace("<title>Color Your Night: dissection</title>", f"<title>{title}: first look</title>")
rows = "".join(f"<tr><td>{k}</td><td class='mono'>{v['pattern']}</td><td>{v['push_ms']:+.0f} ms</td>"
               f"<td>{', '.join(f'{s}: {l:+.0f}' for s, l in v['level_db_by_step'].items())}</td></tr>" for k, v in pats.items())
arr = "".join(f"<tr><td>{n}</td>" + "".join(f"<td>{v if v > -40 else ''}</td>" for v in vals) + "</tr>" for n, vals in amap.items())
html = f"""{head}
<h1>{title}: first look</h1>
<p class="mut">An automatic first dissection (tools/dissect.sh + tools/quick_dissect.py). Part-by-part comparisons come next,
as with Color Your Night and Pull the Trigger.</p>
<h2>Tempo, feel, bar line</h2>
<p><b>{BPM:.1f} BPM</b> (the tempo tracker's candidates {', '.join(f'{c:.1f}' for c in cands)}; the loud snare locks to a two-beat cycle
at {BPM:.1f}: {lockv:.2f}). Off-beat 8ths land at {swing8:.2f} of the beat ({'straight' if swing8 < 0.56 else 'swung'}). The bar line from the
loud crash accents: first downbeat at {t1:.2f} s.</p>
<h2>The groove (16 steps; x = most bars, g = some)</h2>
<table><tr><th>Piece</th><th>Pattern</th><th>Push</th><th>Level by step (dB under its loud hits)</th></tr>{rows}</table>
<h2>Instruments (YourMT3+ census, notes)</h2><p>{', '.join(f'{n} {k}' for n, k in cen)}</p>
<h2>Stems (53-stem model, level vs mix)</h2><p>{', '.join(f'{n} {r:+.1f}' for n, r, _ in inv)}</p>
<h2>Where parts play (dB vs mix per 8-bar block, from bar 0)</h2>
<table><tr><th>Stem</th>{''.join(f'<th>{b}</th>' for b, _, _ in blocks)}</tr>{arr}</table>
</main></body></html>"""
(OUT / "first_look.html").write_text(html, encoding="utf-8")  # never over a hand-written report.html
print(json.dumps({k: q[k] for k in ("bpm", "tempo_candidates", "snare_lock", "swing8")}), {k: v["pattern"] for k, v in pats.items()})
print("census", cen[:8])
