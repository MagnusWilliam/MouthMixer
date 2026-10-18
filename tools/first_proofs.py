"""First part-by-part proofs for a reference already through tools/dissect.sh + tools/quick_dissect.py: the drums
replayed from the DrumSep hits (one sound per drum, its measured level) on the kit that sounds closest; the bass and
the loudest melodic stems transcribed (Basic Pitch) and replayed on every candidate instrument for that kind of stem,
the closest kept (timbre + tone), its tone fitted to the stem. Two 8-bar windows per part, where that part is loudest.
Writes listening/<slug>/round1/<part>_<window>_1_original / _2_mine / _3_compare (original left ear, mine right),
loudness-matched, scores.json (pitch / loudness shape / tone dB, the instrument picked and the runners-up) and
proofs.html. These need no tempo decision: every note plays at its own time.
Usage: python tools/first_proofs.py <slug> "<title>"
"""
import json
import sys
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf
from scipy.signal import fftconvolve

from mouthmixer.arrange import instruments as I
from mouthmixer.arrange import styles  # noqa: F401
from mouthmixer.arrange import tone
from mouthmixer.arrange.render import write_audio
from mouthmixer.reference import notefix as NF
from mouthmixer.reference.analyse import SR, load

slug, title = sys.argv[1], sys.argv[2]
D = Path.home() / "MouthMixer/analysis" / slug
M = next(p for p in (D / "mega_full").glob("*") if p.is_dir())
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "listening" / slug / "round1"
OUT.mkdir(parents=True, exist_ok=True)
q = json.load(open(D / "quick.json"))
BT, FIRST = np.array(q["beats_s"]), q["first_bar_beat"]
mix = load(D / "in" / "mix.wav")
total = mix.shape[1] / SR
rng = np.random.default_rng(0)
bar_t = lambda b: float(np.interp(FIRST + 4 * b, np.arange(len(BT)), BT))
n_bars = int((len(BT) - FIRST) // 4)

# the stems a melodic part may come from, and the instruments worth trying for each
SKIP = ("vocal", "drum", "kick", "snare", "toms", "hh", "hi-hat", "cymbal", "ride", "crash", "bass", "other", "fx",
        "percussion", "click")
CANDS = [(("cello",), ["sfz:cellos", "sfz:cellos_spic"]),
         (("violin", "viola", "strings", "orchestra"), ["sfz:violins", "sfz:violins_spic", "sfz:violin_solo", "sfz:violas"]),
         (("electric-guitar", "guitar"), ["sfz:gtr_black", "sfz:gtr_combo", "sfz:hollow", "sfz:egtr_clean", "sfz:egtr_drive",
                                          "sfz:guitar_clean"]),
         (("piano",), ["sfz:piano", "sfz:rhodes"]),
         (("keys", "electric-piano", "rhodes"), ["sfz:rhodes", "synth:epiano_cyn", "sfz:piano", "synth:organ_cyn"]),
         (("organ",), ["synth:organ_cyn", "sfz:rhodes"]),
         (("sax", "wind", "woodwind"), ["sfz:tenor_sax", "sfz:weresax", "sfz:flute"]),
         (("flute",), ["sfz:flute", "sfz:flute_exp"]),
         (("trumpet",), ["sfz:trumpet_ff", "sfz:trumpet", "sfz:trumpet_stac"]),
         (("trombone",), ["sfz:trombone", "sfz:horn"]),
         (("brass", "horn"), ["sfz:trumpet_ff", "sfz:trombone", "sfz:horn", "sfz:tenor_sax"]),
         (("harp",), ["sfz:harp"]),
         (("synth", "pad", "lead"), ["synth:epiano_cyn", "synth:organ_cyn", "sfz:rhodes", "sfz:violins"])]
BASS = ["sfz:bass_finger", "sfz:swagbass", "sfz:bass_stac"]
KITS = ["kit:ptt", "kit:cyn", "kit:unruly", "kit:muldjord"]
GM = {"kick": 36, "snare": 38, "hh": 42, "ride": 51, "crash": 49, "toms": 47}


def cands_for(stem):
    for keys, insts in CANDS:
        if any(k in stem for k in keys):
            return insts
    return None


def level(x, a, b):
    s = x.mean(axis=0)[int(a * SR):int(b * SR)]
    return 20 * np.log10(np.sqrt(np.mean(s ** 2)) + 1e-9)


def windows(x, k=2):
    """The k loudest 8-bar blocks of this part, not next to each other."""
    blocks = [(level(x, bar_t(b), bar_t(b + 8)), b) for b in range(0, max(1, n_bars - 7), 4)]
    picks = []
    for lv, b in sorted(blocks, reverse=True):
        if all(abs(b - p) >= 8 for p in picks):
            picks.append(b)
        if len(picks) == k:
            break
    return [(f"bars{b + 1}-{b + 8}", bar_t(b), bar_t(b + 8)) for b in sorted(picks)]


def active_rms(x):
    m = x.mean(axis=0)
    f = np.sqrt(np.abs(fftconvolve(m ** 2, np.ones(4410) / 4410, mode="same")))
    on = f > f.max() * 0.05
    return float(np.sqrt(np.mean(m[on] ** 2))) if on.any() else 1e-9


def env_match(y, x, win=0.15, lo_db=-15.0, hi_db=6.0):
    """Mine follows the original's loudness moment to moment (swells, accents), shape only."""
    n = x.shape[1]  # a render can come out a sample longer or shorter than the stem
    y = y[:, :n] if y.shape[1] >= n else np.pad(y, ((0, 0), (0, n - y.shape[1])))
    k = int(win * SR)
    ker = np.hanning(k) / np.hanning(k).sum()
    ex = np.sqrt(np.abs(fftconvolve(x.mean(axis=0) ** 2, ker, mode="same"))) + 1e-6
    ey = np.sqrt(np.abs(fftconvolve(y.mean(axis=0) ** 2, ker, mode="same"))) + 1e-6
    g = 20 * np.log10(ex / ey)
    g -= np.median(g[ey > ey.max() * 0.05])
    return (y * (10 ** (np.clip(g, lo_db, hi_db) / 20))[None, :]).astype(np.float32)


def seg(x, a, b):
    return x[:, int(a * SR):int(b * SR)]


def tone_db(o, m):
    """Band distance over the bands the original really has (within 40 dB of its loudest; below that is bleed and
    noise), mine floored at -60 so a band it lacks counts as missing, not as -200 dB."""
    bo, bm = tone.bands(o), np.maximum(tone.bands(m), -60)
    ok = bo > -40
    return float(np.sqrt(np.mean((bm - bo)[ok] ** 2))) if ok.any() else float("nan")


def measures(o, m):
    """pitch: chroma agreement where the original sounds; shape: loudness-curve correlation; tone: band distance dB."""
    om, mm = o.mean(axis=0), m.mean(axis=0)
    co = librosa.feature.chroma_cqt(y=om, sr=SR, hop_length=2048)
    cm = librosa.feature.chroma_cqt(y=mm, sr=SR, hop_length=2048)
    eo = librosa.feature.rms(y=om, hop_length=2048)[0]
    em = librosa.feature.rms(y=mm, hop_length=2048)[0]
    n = min(co.shape[1], cm.shape[1], len(eo), len(em))
    eo, em = eo[:n], em[:n]
    act = eo > eo.max() * 0.1
    cos = np.sum(co[:, :n] * cm[:, :n], axis=0) / (np.linalg.norm(co[:, :n], axis=0) * np.linalg.norm(cm[:, :n], axis=0) + 1e-9)
    shape = float(np.corrcoef(20 * np.log10(eo + 1e-6), 20 * np.log10(em + 1e-6))[0, 1])
    tdb = tone_db(om, mm)
    return round(float(np.mean(cos[act])) if act.any() else 0.0, 2), round(shape, 2), round(tdb, 1)


def mfcc_d(o, m):
    a = librosa.feature.mfcc(y=o, sr=SR, n_mfcc=13)
    b = librosa.feature.mfcc(y=m, sr=SR, n_mfcc=13)
    act = librosa.feature.rms(y=o)[0] > librosa.feature.rms(y=o)[0].max() * 0.1
    act = act[:min(a.shape[1], b.shape[1])]
    return float(np.linalg.norm(a[1:, :len(act)][:, act].mean(axis=1) - b[1:, :len(act)][:, act].mean(axis=1)))


def poly(x, name):
    from basic_pitch import ICASSP_2022_MODEL_PATH
    from basic_pitch.inference import predict

    p = OUT / f"_{name}.wav"
    sf.write(str(p), x.T, SR)
    try:
        _, _, ev = predict(str(p), ICASSP_2022_MODEL_PATH, onset_threshold=0.5, frame_threshold=0.3, minimum_note_length=60)
    finally:
        p.unlink()
    return [{"t": float(s), "dur": float(e - s), "pitch": int(pi), "amp": float(a)} for s, e, pi, a, *_ in ev if 21 <= pi <= 108]


ns_of = lambda ns: [(n["t"], max(0.05, n["dur"]), n["pitch"], int(np.clip(40 + 180 * n.get("amp", 0.5), 25, 120))) for n in ns]


def write(part, where, a, b, x, y):
    o, m = seg(x, a, b), seg(y, a, b)
    m = m * (active_rms(o) / (active_rms(m) + 1e-12))
    pk = max(np.abs(o).max(), np.abs(m).max(), 1e-9)
    o, m = o / pk * 0.85, m / pk * 0.85
    write_audio(o, OUT / f"{part}_{where}_1_original.ogg")
    write_audio(m, OUT / f"{part}_{where}_2_mine.ogg")
    write_audio(np.stack([o.mean(axis=0), m.mean(axis=0)]), OUT / f"{part}_{where}_3_compare.ogg")
    return measures(o, m)


def shootout(x, notes, cands, wins, render):
    """Each candidate on the part's notes in its windows: timbre (MFCC) + tone distance after a fit; the closest wins."""
    res = []
    for c in cands:
        rg = I.SAMPLED.get(c, {}).get("range")
        play = notes
        if rg and notes and notes[0][2] < 128:  # (drum notes are kit keys, not pitches)
            play = [n for n in notes if rg[0] <= n[2] <= rg[1]]
            if len(play) < 0.85 * len(notes):  # a few strays (bleed, octave slips) are dropped; more means wrong instrument
                print("  skip", c, f"(plays only {len(play)}/{len(notes)} of this part's notes)", flush=True)
                continue
        try:
            y = render(c, play)
        except Exception as e:  # a missing sample set: skip it, say so
            print("  skip", c, type(e).__name__, flush=True)
            continue
        sc = []
        for _, a, b in wins:
            o, m = seg(x, a, b).mean(axis=0), seg(y, a, b).mean(axis=0)
            if np.abs(m).max() < 1e-5:
                continue
            g = tone.neutral(tone.fit(o, lambda: m), limit_db=12)
            fm = tone.apply(m[None, :], g)[0]
            sc.append(mfcc_d(o, fm) / 10 + tone_db(o, fm))
        if sc:
            res.append((float(np.mean(sc)), c, y, len(notes) - len(play)))
    if not res and len(cands) > 1:
        # nobody covers the whole part: a section (trumpet over sax over trombone). Each note goes to the candidate whose
        # range centre is nearest among those that can play it; the section is one more candidate.
        SECTION = ["sfz:trumpet_ff", "sfz:tenor_sax", "sfz:trombone"]  # one voice per register, as a real section
        TOP = "sfz:flute"  # only for notes above every brass instrument (a high voice the section can't reach)
        use = [c for c in SECTION if c in cands] if sum(c in cands for c in SECTION) >= 2 else cands
        rgs = {c: I.SAMPLED[c]["range"] for c in use if I.SAMPLED.get(c, {}).get("range")}
        split = {}
        for nt in notes:
            ok = [c for c, (lo, hi) in rgs.items() if lo <= nt[2] <= hi]
            if not ok and TOP in cands and nt[2] > max(hi for _, hi in rgs.values()):
                split.setdefault(TOP, []).append(nt)
                continue
            if ok:
                split.setdefault(min(ok, key=lambda c: abs((rgs[c][0] + rgs[c][1]) / 2 - nt[2])), []).append(nt)
        if split and sum(map(len, split.values())) >= 0.85 * len(notes):
            y = sum(render(c, ns) for c, ns in split.items())
            sc = [mfcc_d(seg(x, a, b).mean(axis=0), seg(y, a, b).mean(axis=0)) / 10
                  + tone_db(seg(x, a, b).mean(axis=0), seg(y, a, b).mean(axis=0)) for _, a, b in wins]
            name = "section: " + " + ".join(f"{c.split(':')[-1]} ({len(ns)})" for c, ns in sorted(split.items(), key=lambda kv: -len(kv[1])))
            res.append((float(np.mean(sc)), name, y, len(notes) - sum(map(len, split.values()))))
    res.sort(key=lambda r: r[0])
    return res


ONE_VOICE = ("sax", "flute", "trumpet", "trombone", "horn", "violin", "viola", "cello")


def drop_overtones(raw):
    """A note starting with another an octave, a twelfth or two octaves below it is that note's overtone, heard by the
    transcriber as a second note (It's Going Down Now's horns: 47 of 126). For parts whose players sound one note each."""
    return [n for n in raw if not any(m is not n and m["pitch"] in (n["pitch"] - 12, n["pitch"] - 19, n["pitch"] - 24)
                                      and abs(m["t"] - n["t"]) < 0.06 for m in raw)]


def in_windows(notes, wins, pad=1.0):
    return [n for n in notes if any(a - pad <= n[0] < b + pad for _, a, b in wins)]


def fit_whole(x, y, wins):
    """Tone fitted per window: a part's sound can change between sections (Burn My Dread's bass is bright in one,
    dark and round in the next), and one curve for both matched neither."""
    y = y.copy()
    for _, a, b in wins:
        sa, sb = int(a * SR), int(b * SR)
        g = tone.neutral(tone.fit(seg(x, a, b).mean(axis=0), lambda: seg(y, a, b).mean(axis=0)), limit_db=12)
        y[:, sa:sb] = tone.apply(y[:, sa:sb], g)
    return y


def changes(x, wins):
    """How far the original part's own sound moves between its windows (dB): over ~6, it's a different sound."""
    if len(wins) < 2:
        return 0.0
    return round(tone_db(seg(x, wins[0][1], wins[0][2]).mean(axis=0), seg(x, wins[1][1], wins[1][2]).mean(axis=0)), 1)


report = {}
# ---- drums: every DrumSep hit, its level as a velocity, on each kit; the closest kit by tone over the windows
files = {p.stem.split("_(")[1].split(")")[0].lower(): p for p in (D / "drumsep").glob("*.wav")}
x = load(D / "stems_sw" / "drums.wav")
wins = windows(x)
dn = []
for piece, f in files.items():
    if piece not in GM:
        continue
    z = load(f).mean(axis=0)
    env = librosa.onset.onset_strength(y=z, sr=SR, hop_length=256)
    on = librosa.onset.onset_detect(onset_envelope=env, sr=SR, hop_length=256, units="time", delta=0.08)
    lv = np.array([20 * np.log10(np.sqrt(np.mean(z[int(t * SR):int(t * SR) + 2205] ** 2)) + 1e-9) for t in on])
    if not len(lv):
        continue
    ref = np.percentile(lv, 90)
    keep = lv > ref - 30  # quieter than that is bleed from the other drums
    dn += [(float(t), 0.2, GM[piece], int(np.clip(110 + (l - ref) / 0.5, 30, 127))) for t, l in zip(on[keep], lv[keep])]
dn = in_windows(sorted(dn), wins)
res = shootout(x, dn, KITS, wins, lambda c, ns: I.render(c, ns, total, rng))
if res:
    y = fit_whole(x, res[0][2], wins)
    report["drums"] = {"instrument": res[0][1], "runners_up": [r[1] for r in res[1:3]], "windows": {}}
    for w, a, b in wins:
        report["drums"]["windows"][w] = write("drums", w, a, b, x, y)
    print("drums", report["drums"], flush=True)
# ---- bass
x = load(D / "stems_sw" / "bass.wav")
if level(x, 0, total) > -60:
    wins = windows(x)
    raw = [n for n in poly(x, "bass") if n["pitch"] < 64]
    C = NF.cqt_db(x.mean(axis=0))
    ns = in_windows(ns_of(NF.snap(NF.retune(NF.gate(raw, x.mean(axis=0)), C), x.mean(axis=0))), wins)
    res = shootout(x, ns, BASS, wins, lambda c, n: I.render(c, n, total, rng))
    if res:
        y = env_match(fit_whole(x, res[0][2], wins), x)
        report["bass"] = {"sound_change_db": changes(x, wins), "instrument": res[0][1], "runners_up": [r[1] for r in res[1:3]], "notes": len(ns), "windows": {}}
        for w, a, b in wins:
            report["bass"]["windows"][w] = write("bass", w, a, b, x, y)
        print("bass", report["bass"], flush=True)
# ---- the loudest melodic parts (the 53-stem model). Its stems overlap: one sound can land in several (Burn My Dread's
# guitar was also "electric-guitar" and "strings", 0.90-0.95 alike), so stems that are the same signal are one part,
# and that part is tried on every candidate its tags suggest (the shoot-out decides guitar or strings). Up to four.
inv = [(n, r) for n, r in q["inventory"] if not any(s in n for s in SKIP) and cands_for(n)]
groups = []  # [names], loudest first
sig = {}
for stem, lvl in inv:
    z = load(M / f"{stem}.wav").mean(axis=0)
    sig[stem] = z / (np.linalg.norm(z) + 1e-9)
    for g in groups:
        if float(np.dot(sig[g[0]], sig[stem])) > 0.6:
            g.append(stem)
            break
    else:
        groups.append([stem])
for g in groups[:4]:
    stem, lvl = g[0], dict(inv)[g[0]]
    x = load(M / f"{stem}.wav")
    wins = windows(x)
    raw = NF.gate(poly(x, stem), x.mean(axis=0))
    pool = list(dict.fromkeys(c for n in g for c in cands_for(n)))
    one_voice = all(any(k in c for k in ONE_VOICE) for c in pool)
    if one_voice:
        raw = drop_overtones(raw)
    ns = in_windows(ns_of(raw), wins)
    if len(ns) < 8:
        print("few notes in", stem, len(ns))
        continue
    res = shootout(x, ns, pool, wins, lambda c, n: I.render(c, n, total, rng))
    if not res:
        continue
    y = env_match(fit_whole(x, res[0][2], wins), x)
    stem = next((n for n in g if res[0][1] in cands_for(n)), stem)  # (a section keeps the loudest tag)  # named after the tag the winner fits
    report[stem] = {"sound_change_db": changes(x, wins), "instrument": res[0][1], "dropped_out_of_range": res[0][3], "runners_up": [r[1] for r in res[1:3]], "level_db": lvl, "notes": len(ns),
                    "also_tagged": [n for n in g if n != stem], "tried": pool, "overtones_dropped": one_voice, "windows": {}}
    for w, a, b in wins:
        report[stem]["windows"][w] = write(stem, w, a, b, x, y)
    print(stem, report[stem], flush=True)
(OUT / "scores.json").write_text(json.dumps(report, indent=1))
# ---- the page
head = "\n".join((ROOT / "listening/color-your-night/report.html").read_text(encoding="utf-8").splitlines()[:23])
head = head.replace("<title>Color Your Night: dissection</title>", f"<title>{title}: round 1</title>")
rows = ""
for part, r in report.items():
    for w, (p, s, t) in r["windows"].items():
        if r.get("sound_change_db", 0) > 6:
            w0 = list(r["windows"])
            part_note = f"<br><span class='mut'>its sound changes between {w0[0]} and {w0[-1]} ({r['sound_change_db']} dB apart): a different patch or effect there</span>"
        else:
            part_note = ""
        tag = f" (the separator also called it {', '.join(r['also_tagged'])}: one sound)" if r.get("also_tagged") else ""
        rows += (f"<tr><td>{part}{tag}{part_note}</td><td>{w}</td><td><audio controls src='{part}_{w}_3_compare.ogg'></audio></td>"
                 f"<td>{p} / {s} / {t}</td><td>{r['instrument']}</td><td>{', '.join(r['runners_up'])}</td><td></td></tr>")
(OUT / "proofs.html").write_text(f"""{head}
<h1>{title}: original against mine, round 1</h1>
<p class="mut">Each part transcribed and replayed on the instrument that measured closest (tried against the others listed),
its tone fitted to the stem. Files in this folder: <code>_1_original</code>, <code>_2_mine</code>, <code>_3_compare</code>
(original left ear, mine right; the player below is the compare file). Measures: pitch (chroma agreement, 1 = same notes) /
loudness shape (correlation, 1 = same swells and accents) / tone (dB apart, lower is closer). A first automatic pass:
weak parts show where the next round's work is.</p>
<table><tr><th>Part</th><th>Where</th><th>Compare</th><th>Pitch / shape / tone</th><th>Played on</th><th>Also tried (next closest)</th><th>Your take</th></tr>{rows}</table>
</main></body></html>""", encoding="utf-8")
print("DONE", slug, len(report), "parts")
