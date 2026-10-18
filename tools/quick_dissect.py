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

from mouthmixer.arrange.render import write_audio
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
crash_t, crash_l = H.get("crash", (np.array([]), np.array([])))
top = crash_t[crash_l >= np.percentile(crash_l, 97)] if len(crash_l) else crash_t


def beats_of(bpm):
    """Tracked beats near this tempo (a live or drifting tempo smears a fixed grid; 0.1 BPM off over a 4-minute song
    is 0.4 of a beat), rotated so beat 0 is a bar start: the snare's backbeat on 2 and 4, the loudest crashes on 1."""
    _, bt = librosa.beat.beat_track(onset_envelope=oenv, sr=SR, hop_length=512, bpm=bpm, tightness=400, units="time")  # bpm, not start_bpm: a hint let the tracker wander to 2x (Mass Destruction 238)
    pos = lambda t: np.interp(t, bt, np.arange(len(bt)), left=np.nan, right=np.nan)
    sn = pos(loud)
    sn = sn[~np.isnan(sn)]
    on_beat = np.abs(sn - np.round(sn)) < 0.15
    back = np.bincount(np.round(sn[on_beat]).astype(int) % 2, minlength=2)  # parity of the backbeat
    cr = pos(top)
    cr = np.round(cr[~np.isnan(cr)]).astype(int)
    down = int(np.argmax([np.sum(cr % 4 == r) for r in range(4) if r % 2 != int(np.argmax(back)) % 2] or [0]))
    starts = [r for r in range(4) if r % 2 != int(np.argmax(back)) % 2]
    return bt, starts[down] if starts else 0


def steps_of(t, bt, first):
    """Each hit's 16th-step within the bar (0-15), and its offset from that step in ms."""
    pos = np.interp(t, bt, np.arange(len(bt)), left=np.nan, right=np.nan) - first
    ok = ~np.isnan(pos) & (pos >= 0)
    beat = np.median(np.diff(bt))
    q = pos[ok] * 4
    return np.round(q).astype(int) % 16, (q - np.round(q)) / 4 * beat * 1000, ok


def crisp(bt, first):
    """How cleanly kick and snare fall into a repeating 16-step bar (1 = every step always or never hit)."""
    nb = max(1.0, (len(bt) - first) / 4)
    out = []
    for k in ("kick", "snare"):
        t = H.get(k, (np.array([]),))[0]
        if len(t):
            st, _, _ = steps_of(t, bt, first)
            c = np.clip(np.bincount(st, minlength=16) / nb, 0, 1)
            out.append(float(np.mean(np.abs(2 * c - 1))))
    return float(np.mean(out)) if out else 0.0


# Tempo: candidates folded into 72-160 (a faster grid always looks crisper, more empty steps; Burn My Dread's 194 is
# 97 double), each refined on the snare's two-beat cycle, then the crispest bar wins (Pull the Trigger: 146, not 97.5).
scored = []
for c in sorted({round(x, 1) for c in cands for x in (c, c / 2, c * 2) if 72 <= x < 160}):
    grid = np.arange(c - 2, c + 2, 0.02)
    bpm = float(max(grid, key=lambda b: lock(loud, 2 * 60 / b)))
    bt, first = beats_of(bpm)
    scored.append((crisp(bt, first), lock(loud, 2 * 60 / bpm), bpm, bt, first))
if not scored:  # no usable drum tempo (a quiet or drumless track): the beat tracker on the whole mix
    oenv = librosa.onset.onset_strength(y=mix.mean(axis=0), sr=SR, hop_length=512)
    _, bt = librosa.beat.beat_track(onset_envelope=oenv, sr=SR, hop_length=512, units="time")
    scored = [(0.0, 0.0, 120.0, bt if len(bt) > 8 else np.arange(0, dur, 0.5), 0)]
crispv, lockv, BPM, BT, FIRST = max(scored, key=lambda x: x[0])
BPM = 60 / float(np.polyfit(np.arange(len(BT)), BT, 1)[0])  # the average tempo over the tracked beats
BEAT = 60 / BPM
t1 = float(BT[FIRST])
scored = [(c, l, b) for c, l, b, _, _ in scored]
# ---- swing: where the hats' off-beat 8ths land
hh_t = H.get("hh", (np.array([]),))[0]
_, _, okh = steps_of(hh_t, BT, FIRST) if len(hh_t) else (None, None, np.array([], bool))
fr = (np.interp(hh_t, BT, np.arange(len(BT))) - FIRST)[okh] % 1 if len(hh_t) else np.array([])
swing8 = float(np.median(fr[(fr > 0.3) & (fr < 0.85)])) if len(fr) else 0.5
# ---- each piece's 16-step pattern (x = most bars, g = some), level under its loud hits, push
pats = {}
nbars = (len(BT) - FIRST) / 4
for k, (t, l) in H.items():
    if not len(t):
        continue
    st, dev, ok = steps_of(t, BT, FIRST)
    l = l[ok]
    if len(l) < 8:  # a piece that barely plays (or bleed): no pattern to read
        continue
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
bar_t = lambda b: float(np.interp(FIRST + 4 * b, np.arange(len(BT)), BT, right=BT[-1] + (FIRST + 4 * b - len(BT) + 1) * BEAT))
blocks = [(b, bar_t(b), bar_t(b + 8)) for b in range(0, int(nbars), 8)]
amap = {n: [round(float(20 * np.log10(np.sqrt(np.mean(x[int(a * SR):int(min(e, dur) * SR)] ** 2)) / ref + 1e-9)), 0)
            for _, a, e in blocks] for n, _, x in inv[:14]}
q = {"bpm": round(BPM, 2), "tempo_candidates": [round(c, 1) for c in cands], "snare_lock": round(lockv, 2),
     "crispness": {round(b, 1): round(c, 2) for c, _, b in scored},
     "downbeat_s": round(float(t1), 3), "swing8": round(swing8, 3), "drums": pats, "census": cen,
     "inventory": [(n, r) for n, r, _ in inv], "blocks": [b for b, _, _ in blocks], "arrangement_db": amap}
(D / "quick.json").write_text(json.dumps(q, indent=1))
# ---- half or double? A snare as loud on every beat as on 2 and 4 reads equally well as a backbeat at twice the tempo
# (Burn My Dread 97.5/195, It's Going Down Now 84/168). The numbers can't settle it; two 30 s click checks for the ear.
sl = pats.get("snare", {}).get("level_db_by_step", {})
every_beat = all(sl.get(st, -99) > -6 for st in (0, 4, 8, 12))
checks = []
if every_beat:
    a0 = t1 + 32 * BEAT
    seg = mix[:, int(a0 * SR):int(min(dur, a0 + 30) * SR)]
    seg = seg / (np.abs(seg).max() + 1e-9) * 0.6
    n = int(0.03 * SR)
    tt = np.arange(n) / SR
    for f in (1, 2):  # clicks on the tracked beats (a fixed tempo drifted ~100 ms in 20 s), and halfway between at 2x
        y = seg.copy()
        js = np.arange(FIRST, len(BT) - 1)
        clicks = [(BT[j], (j - FIRST) % 4 == 0) for j in js]
        if f == 2:
            clicks += [((BT[j] + BT[j + 1]) / 2, False) for j in js]
        for t, hi in clicks:
            if a0 <= t < a0 + seg.shape[1] / SR:
                c = np.sin(2 * np.pi * (1600 if hi else 1000) * tt) * np.exp(-tt * 120) * (0.5 if hi else 0.3)
                i = int((t - a0) * SR)
                y[:, i:i + n] += c[: y.shape[1] - i]
        name = f"tempo_check_{BPM * f:.0f}.ogg"
        write_audio(y, OUT / name)
        checks.append(name)
q["tempo_question"] = checks
ks = sum(len(H.get(k, (np.array([]),))[0]) for k in ("kick", "snare"))
q["drums_sparse"] = bool(ks < 1.5 * max(1.0, nbars))  # under ~1.5 kick/snare hits a bar: no drum pulse to trust
q["beats_s"] = [round(float(b), 4) for b in BT]
q["first_bar_beat"] = int(FIRST)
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
at {BPM:.1f}: {lockv:.2f}; the tempo whose kick and snare fall most cleanly into a repeating bar wins:
{', '.join(f'{b:.1f} → {c:.2f}' for c, _, b in sorted(scored, key=lambda x: x[2]))}; beats tracked, so a drifting tempo stays on the grid). Off-beat 8ths land at {swing8:.2f} of the beat ({'straight' if swing8 < 0.56 else 'swung'}). The bar line from the
loud crash accents: first downbeat at {t1:.2f} s.</p>
{"<p><b>Few drums here:</b> under ~1.5 kick or snare hits a bar, so this tempo comes from whatever pulse the mix has and may be wrong; the groove table means little.</p>" if q.get("drums_sparse") else ""}
{"<p><b>Tempo question for the ear:</b> the snare is as loud on every beat as on 2 and 4, so this reads equally well at " + f"{BPM:.1f} (a busy breakbeat) or {2 * BPM:.1f} (a plain backbeat). Click checks, one click per beat and a high click on each bar's 1: " + ", ".join(f'<code>{c}</code>' for c in checks) + ". Which one feels like the song's pulse?</p>" if checks else ""}
<h2>The groove (16 steps; x = most bars, g = some)</h2>
<table><tr><th>Piece</th><th>Pattern</th><th>Push</th><th>Level by step (dB under its loud hits)</th></tr>{rows}</table>
<h2>Instruments (YourMT3+ census, notes)</h2><p>{', '.join(f'{n} {k}' for n, k in cen)}</p>
<h2>Stems (53-stem model, level vs mix)</h2><p>{', '.join(f'{n} {r:+.1f}' for n, r, _ in inv)}</p>
<h2>Where parts play (dB vs mix per 8-bar block, from bar 0)</h2>
<table><tr><th>Stem</th>{''.join(f'<th>{b}</th>' for b, _, _ in blocks)}</tr>{arr}</table>
</main></body></html>"""
(OUT / "first_look.html").write_text(html, encoding="utf-8")  # never over a hand-written report.html
print(json.dumps({k: q[k] for k in ("bpm", "crispness", "snare_lock", "swing8")}), {k: v["pattern"] for k, v in pats.items()})
print("census", cen[:8])
