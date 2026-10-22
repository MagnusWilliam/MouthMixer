"""The pattern library behind Blocks' Find panel: hum or beatbox a couple of bars, get established patterns that match
its shape, preview them over your song, drop one in as a block.

Patterns are 2-bar windows (4/4, in beats), in five kinds: drums, bass, chords, melody, riff. Sources:
- "groove": real drummers (Google Magenta's Groove MIDI Dataset, CC BY 4.0), cut into 2-bar grooves, tagged by style;
- "song": real songs (Lakh MIDI "clean_midi", artist / title known): drums, bass line, chord parts, melody and riffs.
  Copyrighted: fine for ideas and learning, change them before releasing a song (the page says so on each one);
- "made": generated here: chord progressions (Persona-style colours: m9, maj7, 7sus4...) on rhythm templates, and
  bass lines on them.
Pitched patterns are stored relative to their own key (tonic = 0) and put into your song's key and register on use.

Matching is by shape, so a rough hum still finds clean patterns:
- drums: where kicks, snares and hats land on the 16th grid (32 steps), weighted by how loud each hit is;
- melody / riff / bass: the pitch contour (relative to its middle, so any key) and the rhythm (where notes start);
- chords: how well each progression's chord tones cover the notes you hummed, half a bar at a time, in your key.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np

from .. import config

KINDS = ("drums", "bass", "chords", "melody", "riff")
STEPS = 32  # two bars of 16ths
KS_MAJ = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
KS_MIN = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
LANE = {35: 0, 36: 0, 38: 1, 40: 1, 37: 1, 39: 1, 42: 2, 44: 2, 46: 2, 51: 2, 53: 2, 59: 2}  # kick / snare / hats


def root() -> Path:
    p = config.home() / "blocks" / "patterns"
    p.mkdir(parents=True, exist_ok=True)
    return p


# ------------------------------------------------------------------ features
def drum_grid(notes) -> np.ndarray:
    """3 lanes x 32 steps, each cell the loudest hit there (0..1)."""
    g = np.zeros((3, STEPS), np.float32)
    for b, _, p, v in notes:
        lane = LANE.get(int(p))
        st = int(round(b * 4))
        if lane is not None and 0 <= st < STEPS:
            g[lane, st] = max(g[lane, st], v / 127)
    return g


def contour(notes) -> tuple[np.ndarray, np.ndarray]:
    """Pitch over the 32 steps (each step holds the latest note, relative to the line's median) and the onsets."""
    c = np.full(STEPS, np.nan, np.float32)
    on = np.zeros(STEPS, np.float32)
    ns = sorted(notes)
    if not ns:
        return np.zeros(STEPS, np.float32), on
    med = float(np.median([n[2] for n in ns]))
    for b, ln, p, v in ns:
        st = int(round(b * 4))
        if 0 <= st < STEPS:
            on[st] = 1
            c[st:] = p - med
    first = next((x for x in c if not np.isnan(x)), 0.0)
    c[np.isnan(c)] = first
    return c, on


def key_of(notes) -> tuple[int, str]:
    """Krumhansl key estimate from duration-weighted pitch classes."""
    h = np.zeros(12)
    for _, ln, p, v in notes:
        h[int(p) % 12] += max(0.1, ln)
    if h.sum() == 0:
        return 0, "minor"
    best = max(((np.corrcoef(h, np.roll(prof, k))[0, 1], k, m) for m, prof in (("major", KS_MAJ), ("minor", KS_MIN)) for k in range(12)))
    return best[1], best[2]


# ------------------------------------------------------------------ library build
CHORD_TONES = {"maj": [0, 4, 7], "min": [0, 3, 7], "maj7": [0, 4, 7, 11], "min7": [0, 3, 7, 10], "dom7": [0, 4, 7, 10],
               "min9": [0, 3, 7, 10, 14], "maj9": [0, 4, 7, 11, 14], "sus4": [0, 5, 7], "7sus4": [0, 5, 7, 10],
               "dim": [0, 3, 6], "m7b5": [0, 3, 6, 10], "add9": [0, 4, 7, 14], "dom9": [0, 4, 7, 10, 14], "6": [0, 4, 7, 9], "m6": [0, 3, 7, 9]}
# progressions as (degree semitones from the tonic, quality) per half bar; mode: the key they live in
PROGS = {
    "minor": [
        ("i-VI-VII-i (heist)", [(0, "min9"), (0, "min7"), (8, "maj7"), (8, "maj9"), (10, "dom7"), (10, "7sus4"), (0, "min9"), (0, "min7")]),
        ("i-iv-VII-III (night drive)", [(0, "min9"), (0, "min9"), (5, "min7"), (5, "min7"), (10, "dom9"), (10, "dom7"), (3, "maj7"), (3, "maj9")]),
        ("i-VI-iv-V (dramatic)", [(0, "min7"), (0, "min7"), (8, "maj7"), (8, "maj7"), (5, "min7"), (5, "min9"), (7, "7sus4"), (7, "dom7")]),
        ("i-VII-VI-V (andalusian)", [(0, "min"), (0, "min"), (10, "maj"), (10, "maj"), (8, "maj7"), (8, "maj7"), (7, "dom7"), (7, "dom7")]),
        ("ii-V-i (jazz minor)", [(2, "m7b5"), (2, "m7b5"), (7, "dom7"), (7, "dom7"), (0, "min9"), (0, "min9"), (0, "min7"), (0, "min7")]),
        ("i-iv-i-V (acid jazz)", [(0, "min9"), (0, "min9"), (5, "min9"), (5, "min9"), (0, "min9"), (0, "min7"), (7, "7sus4"), (7, "dom9")]),
        ("VI-VII-i (rise)", [(8, "maj7"), (8, "maj9"), (10, "dom7"), (10, "7sus4"), (0, "min9"), (0, "min9"), (0, "min7"), (0, "min7")]),
        ("i-v-VI-III (P5-ish)", [(0, "min9"), (0, "min7"), (7, "min7"), (7, "min7"), (8, "maj7"), (8, "maj9"), (3, "maj7"), (3, "add9")]),
        ("iv-v-i (soulful)", [(5, "min9"), (5, "min9"), (7, "min7"), (7, "dom7"), (0, "min9"), (0, "min9"), (0, "min7"), (0, "min7")]),
        ("i-III-VII-IV (bright minor)", [(0, "min7"), (0, "min7"), (3, "maj7"), (3, "maj7"), (10, "maj"), (10, "maj"), (5, "dom7"), (5, "dom9")]),
        ("chromatic slide", [(0, "min9"), (0, "min9"), (11, "maj7"), (11, "maj7"), (10, "min9"), (10, "min9"), (9, "dom7"), (9, "7sus4")]),
        ("Dorian vamp", [(0, "min9"), (0, "min9"), (0, "min9"), (0, "min9"), (5, "dom9"), (5, "dom9"), (5, "dom9"), (5, "dom7")]),
    ],
    "major": [
        ("I-V-vi-IV (pop)", [(0, "maj"), (0, "add9"), (7, "maj"), (7, "maj"), (9, "min7"), (9, "min7"), (5, "maj7"), (5, "maj7")]),
        ("ii-V-I (jazz)", [(2, "min9"), (2, "min9"), (7, "dom9"), (7, "dom7"), (0, "maj9"), (0, "maj9"), (0, "maj7"), (0, "6")]),
        ("IV-V-iii-vi (J-pop royal road)", [(5, "maj7"), (5, "maj7"), (7, "7sus4"), (7, "dom7"), (4, "min7"), (4, "min7"), (9, "min9"), (9, "min7")]),
        ("I-vi-IV-V (50s)", [(0, "maj7"), (0, "maj7"), (9, "min7"), (9, "min7"), (5, "maj7"), (5, "maj9"), (7, "dom7"), (7, "dom9")]),
        ("vi-IV-I-V (anthem)", [(9, "min7"), (9, "min7"), (5, "maj7"), (5, "maj7"), (0, "add9"), (0, "add9"), (7, "maj"), (7, "7sus4")]),
        ("I-iii-IV-iv (bittersweet)", [(0, "maj7"), (0, "maj9"), (4, "min7"), (4, "min7"), (5, "maj7"), (5, "maj7"), (5, "m6"), (5, "m6")]),
        ("IVmaj7-iii7-vi7 (city pop)", [(5, "maj9"), (5, "maj7"), (4, "min7"), (4, "min7"), (9, "min9"), (9, "min7"), (7, "7sus4"), (7, "dom9")]),
        ("I-V/vii-vi-I/V (walk down)", [(0, "maj"), (0, "maj"), (11, "maj"), (11, "maj"), (9, "min"), (9, "min7"), (7, "maj"), (7, "dom7")]),
        ("disco I-ii", [(0, "maj7"), (0, "maj9"), (2, "min7"), (2, "min9"), (0, "maj7"), (0, "maj9"), (2, "min7"), (2, "min9")]),
        ("I-IV-I-V (rock)", [(0, "maj"), (0, "maj"), (5, "maj"), (5, "maj"), (0, "maj"), (0, "maj"), (7, "maj"), (7, "maj")]),
        ("ii-iii-IV-V (rising)", [(2, "min7"), (2, "min7"), (4, "min7"), (4, "min7"), (5, "maj7"), (5, "maj7"), (7, "7sus4"), (7, "dom9")]),
        ("I-bVII-IV (mixolydian)", [(0, "maj"), (0, "add9"), (10, "maj"), (10, "maj"), (5, "maj"), (5, "maj"), (0, "maj"), (0, "maj")]),
    ],
}
CHORD_RHYTHMS = {  # one bar: (start beat, length) of each chord hit; two bars use it twice
    "held": [(0, 2), (2, 2)], "stabs": [(0, 0.5), (1.5, 0.5), (2, 0.5), (3.5, 0.5)], "push": [(0, 1.5), (1.5, 0.5), (2.5, 1.5)],
    "charleston": [(0, 0.75), (1.5, 0.5), (2, 0.75), (3.5, 0.5)], "offbeat": [(0.5, 0.5), (1.5, 0.5), (2.5, 0.5), (3.5, 0.5)],
    "pads": [(0, 2), (2, 2)], "eighths": [(i * 0.5, 0.45) for i in range(8)],
}
BASS_RHYTHMS = {  # one bar: (start beat, length, which: R root, 5 fifth, O octave, A approach to the next chord)
    "root pump": [(i * 0.5, 0.45, "R") for i in range(8)], "root-fifth": [(0, 1, "R"), (1, 1, "5"), (2, 1, "R"), (3, 1, "5")],
    "octave funk": [(0, 0.25, "R"), (0.75, 0.25, "O"), (1.5, 0.5, "R"), (2.5, 0.25, "R"), (3, 0.25, "O"), (3.5, 0.5, "A")],
    "syncopated": [(0, 0.75, "R"), (0.75, 0.5, "R"), (1.5, 0.5, "5"), (2.5, 0.75, "R"), (3.5, 0.5, "A")],
    "walking": [(0, 1, "R"), (1, 1, "3"), (2, 1, "5"), (3, 1, "A")], "long": [(0, 2, "R"), (2, 1.5, "5"), (3.5, 0.5, "A")],
    "disco octaves": [(i * 0.5, 0.4, "R" if i % 2 == 0 else "O") for i in range(8)],
}


def made_patterns() -> list[dict]:
    """Generated chords and bass lines: every progression x rhythm, in C-relative form. Four chords over the two bars
    (two a bar, as in Pull the Trigger): the progression's 1st, 3rd, 5th and 7th entries."""
    out = []
    for mode, progs in PROGS.items():
        for name, half in progs:
            prog4 = [half[0], half[2], half[4], half[6]]
            for rname, rh in CHORD_RHYTHMS.items():
                notes = []
                for bar in range(2):
                    for st, ln in rh:
                        deg, q = prog4[bar * 2 + int(st // 2)]
                        notes += voiced(deg, q, bar * 4 + st, ln * (0.95 if rname != "pads" else 1.0), 72 if rname != "pads" else 60)
                out.append({"kind": "chords", "src": "made", "name": f"{name}, {rname}", "tags": [mode, rname, "persona colours"],
                            "mode": mode, "bpm": None, "notes": notes, "prog": prog4})
            for bname, br in BASS_RHYTHMS.items():
                notes = []
                for bar in range(2):
                    for st, ln, which in br:
                        hb = bar * 2 + int(st // 2)
                        deg, q = prog4[hb]
                        nxt = prog4[hb + 1][0] if hb < 3 else prog4[0][0]
                        tones = CHORD_TONES[q]
                        pc = {"R": deg, "5": deg + 7, "O": deg, "3": deg + tones[1], "A": nxt - 1}[which] % 12
                        notes.append([bar * 4 + st, ln, 36 + pc + (12 if which == "O" else 0), 100 if st % 1 == 0 else 85])
                out.append({"kind": "bass", "src": "made", "name": f"{name}, {bname}", "tags": [mode, bname], "mode": mode, "bpm": None,
                            "notes": notes})
    return out


def voiced(deg, q, start, ln, vel=72):
    # close voicing between G3 (55) and F#4 (66), each chord tone keeping its pitch class (relative to the key)
    tones = sorted({55 + (deg + i - 55) % 12 for i in CHORD_TONES[q]})
    return [[float(start), float(ln), int(p), vel] for p in tones]


def _windows(notes, beats_per_bar=4, bars=2, stride=2, total_bars=None):
    """Cut a part (notes in beats) into 2-bar windows on the bar grid; notes as [beat in window, len, pitch, vel]."""
    if not notes:
        return []
    last = max(n[0] for n in notes)
    out = []
    for b0 in range(0, int(last // beats_per_bar) + 1, stride):
        a, z = b0 * beats_per_bar, (b0 + bars) * beats_per_bar
        w = [[round(n[0] - a, 3), round(min(n[1], z - n[0]), 3), n[2], n[3]] for n in notes if a <= n[0] < z]
        if w:
            out.append((b0, w))
    return out


def from_midi(path: Path, src: str, title: str, tags: list[str], per_kind: int = 6, drums_only: bool = False) -> list[dict]:
    """All usable 2-bar windows of one MIDI file, by kind, tidied (quantized to 16ths) and de-duplicated."""
    import pretty_midi

    try:
        pm = pretty_midi.PrettyMIDI(str(path))
    except Exception:
        return []
    ts = pm.time_signature_changes
    if ts and any((t.numerator, t.denominator) != (4, 4) for t in ts):
        return []
    tempo_t, tempi = pm.get_tempo_changes()
    if not len(tempi) or len(tempi) > 4:
        return []
    bpm = float(tempi[0])
    spb = 60 / bpm
    beat = lambda t: round(t / spb * 4) / 4
    parts = []
    for ins in pm.instruments:
        ns = [[beat(n.start), max(0.25, beat(n.end) - beat(n.start)), n.pitch, n.velocity] for n in ins.notes]
        if len(ns) < 8:
            continue
        if ins.is_drum:
            parts.append(("drums", ns, ins))
            continue
        if drums_only:
            continue
        starts = {}
        for n in ns:
            starts[n[0]] = starts.get(n[0], 0) + 1
        poly = np.mean(list(starts.values()))
        mean_p = np.mean([n[2] for n in ns])
        if 32 <= ins.program <= 39 or (mean_p < 50 and poly < 1.3):
            kind = "bass"
        elif poly >= 2.2:
            kind = "chords"
        elif poly < 1.3:
            kind = "lead"
        else:
            continue
        parts.append((kind, ns, ins))
    leads = [p for p in parts if p[0] == "lead"]
    if leads:  # the highest monophonic line is the melody, the others riffs
        top = max(leads, key=lambda p: np.mean([n[2] for n in p[1]]))
        parts = [("melody" if p is top else "riff", p[1], p[2]) if p[0] == "lead" else p for p in parts]
    allpitched = [n for k, ns, _ in parts if k != "drums" for n in ns]
    tonic, mode = key_of(allpitched) if allpitched else (0, "minor")
    out, seen = [], set()
    for kind, ns, ins in parts:
        wins = _windows(ns)
        if not wins:
            continue
        keep = []
        for b0, w in wins:
            if kind == "drums":
                g = drum_grid(w)
                if g[0].sum() == 0 or g[1].sum() == 0 or len(w) > 80:
                    continue
                sig = ("d", tuple((g > 0).flatten().tolist()))
            else:
                if kind == "chords":
                    if len(w) < 6 or len(w) > 64:
                        continue
                elif not (4 <= len(w) <= 28):
                    continue
                w = [[n[0], n[1], n[2] - tonic, n[3]] for n in w]  # relative to the key
                sig = (kind, tuple((n[0], n[2] % 12) for n in w))
            if sig in seen:
                continue
            seen.add(sig)
            keep.append((b0, w))
        step = max(1, len(keep) // per_kind)
        for b0, w in keep[::step][:per_kind]:
            name = f"{title}, bars {b0 + 1}-{b0 + 2}" + (f" ({pretty_instrument(ins)})" if kind != "drums" else "")
            out.append({"kind": kind, "src": src, "name": name, "tags": tags, "mode": mode, "bpm": round(bpm, 1), "notes": w})
    return out


def pretty_instrument(ins) -> str:
    import pretty_midi

    try:
        return ins.name.strip() or pretty_midi.program_to_instrument_name(ins.program)
    except Exception:
        return "part"


def build(progress=print, limit_songs: int | None = None) -> dict:
    """Make the library from what's downloaded; writes patterns/<kind>.json + .npz (features)."""
    import tarfile
    import zipfile

    dl = config.home() / "downloads" / "patterns"
    items = made_patterns()
    progress(f"generated: {len(items)}")
    gz = dl / "groove-midionly.zip"
    if gz.exists():
        tmp = dl / "groove"
        if not tmp.exists():  # only the MIDI files (the archive also holds Mac icon files Windows can't name)
            z = zipfile.ZipFile(gz)
            z.extractall(tmp, members=[m for m in z.namelist() if m.lower().endswith((".mid", ".csv"))])
        n0 = len(items)
        for p in sorted(tmp.rglob("*.mid")):
            m = re.match(r"\d+_([a-z\-]+)(?:-[a-z]+)?_(\d+)_(beat|fill)_4-4", p.stem)
            if not m:
                continue
            style, bpm, kind = m.group(1), int(m.group(2)), m.group(3)
            for it in from_midi(p, "groove", f"Real drummer, {style.replace('-', ' ')} {kind} {bpm} BPM", [style.split("-")[0], kind, "real drummer"],
                                per_kind=8, drums_only=True):
                items.append(it)
        progress(f"real drummer grooves: {len(items) - n0}")
    lk = dl / "clean_midi.tar.gz"
    if lk.exists():
        tmp = dl / "clean_midi"
        if not tmp.exists():  # file by file, names made Windows-safe (song titles hold ? : * " and the like)
            bad = re.compile(r'[<>:"|?*]')
            with tarfile.open(lk) as t:
                for m in t:
                    if not m.isfile() or not m.name.lower().endswith(".mid"):
                        continue
                    out = dl / "/".join(bad.sub("_", part).rstrip(" .") for part in m.name.split("/"))
                    out.parent.mkdir(parents=True, exist_ok=True)
                    out.write_bytes(t.extractfile(m).read())
        files = sorted(tmp.rglob("*.mid"))[: limit_songs or None]
        n0 = len(items)
        from concurrent.futures import ProcessPoolExecutor

        with ProcessPoolExecutor(max_workers=6) as ex:
            jobs = [(f, "song", f"{f.parent.name}: " + re.sub(r"[._][0-9]+$", "", f.stem), ["from a real song"]) for f in files]
            for i, res in enumerate(ex.map(_song_job, jobs, chunksize=16)):
                items.extend(res)
                if i % 1000 == 0:
                    progress(f"songs read: {i}/{len(files)}, patterns: {len(items) - n0}")
        progress(f"from real songs: {len(items) - n0}")
    counts = {}
    for k in KINDS:
        sub = [it for it in items if it["kind"] == k]
        for i, it in enumerate(sub):
            it["id"] = f"{k}-{i}"
        (root() / f"{k}.json").write_text(json.dumps(sub))
        feats = {}
        if k == "drums":
            feats["grid"] = np.stack([drum_grid(it["notes"]) for it in sub]).astype(np.float16) if sub else np.zeros((0, 3, STEPS))
        else:
            cs = [contour(it["notes"]) for it in sub]
            feats["contour"] = np.stack([c for c, _ in cs]).astype(np.float16) if sub else np.zeros((0, STEPS))
            feats["onsets"] = np.stack([o for _, o in cs]).astype(np.uint8) if sub else np.zeros((0, STEPS))
            feats["pcs"] = np.stack([halfbar_pcs(it["notes"]) for it in sub]).astype(np.float16) if sub else np.zeros((0, 4, 12))
        np.savez_compressed(root() / f"{k}.npz", **feats)
        counts[k] = len(sub)
    (root() / "info.json").write_text(json.dumps({"counts": counts}))
    progress(f"library: {counts}")
    return counts


def _song_job(args):
    f, src, title, tags = args
    try:
        return from_midi(f, src, title, tags, per_kind=3)
    except Exception:
        return []


def halfbar_pcs(notes) -> np.ndarray:
    """4 half bars x 12 pitch classes (duration-weighted, each half normalised)."""
    h = np.zeros((4, 12), np.float32)
    for b, ln, p, v in notes:
        hb = int(b // 2)
        if 0 <= hb < 4:
            h[hb, int(p) % 12] += max(0.1, min(ln, 2.0))
    s = h.sum(axis=1, keepdims=True)
    return np.where(s > 0, h / np.maximum(s, 1e-9), 0)


# ------------------------------------------------------------------ matching
_LIB: dict = {}


def lib(kind: str):
    if kind not in _LIB:
        jp, npz = root() / f"{kind}.json", root() / f"{kind}.npz"
        if not jp.exists():
            return [], {}
        _LIB[kind] = (json.loads(jp.read_text()), dict(np.load(npz)))
    return _LIB[kind]


def find(kind: str, query: list | None, *, song_tonic: int = 0, song_mode: str = "minor", src: str = "all",
         style: str = "", ref_groove: dict | None = None, ref_bpm: float | None = None, n: int = 40) -> list[dict]:
    """The n best patterns for a query (notes in beats over 1-2 bars, from your hum / beatbox / a block), or the best
    of a category when there's no query. Each result: id, name, tags, src, score (0-100)."""
    items, F = lib(kind)
    if not items:
        return []
    N = len(items)
    score = np.zeros(N, np.float32)
    if query:
        q = [list(x) for x in query]
        if kind == "drums":
            qg = drum_grid(q)
            G = F["grid"].astype(np.float32)
            bars = 1 if max(x[0] for x in q) < 4 else 2
            span = 16 * bars
            w = np.array([1.2, 1.0, 0.6])[:, None]
            a = (qg[:, :span] > 0).astype(np.float32) * w
            cand = [(G[:, :, :span] > 0).astype(np.float32)]
            if bars == 1:
                cand.append((G[:, :, 16:32] > 0).astype(np.float32))
            sims = []
            for B in cand:
                inter = (B * a[None]).sum(axis=(1, 2))
                union = ((B * w[None]) + a[None] - B * a[None]).sum(axis=(1, 2)) + 1e-6
                sims.append(inter / union)
            score = np.max(sims, axis=0) * 100
        elif kind == "chords":
            qp = halfbar_pcs([[x[0], x[1], x[2] - song_tonic, x[3]] for x in q])
            P = F["pcs"].astype(np.float32)
            have = qp.sum(axis=1) > 0
            if have.any():
                cov = (P[:, have, :] > 0.05).astype(np.float32) * qp[have][None]
                score = cov.sum(axis=(1, 2)) / have.sum() * 100
        else:
            qc, qo = contour(q)
            C, O = F["contour"].astype(np.float32), F["onsets"].astype(np.float32)
            bars = 1 if max(x[0] for x in q) < 4 else 2
            span = 16 * bars
            best = None
            for off in ([0, 16] if bars == 1 else [0]):
                c = C[:, off:off + span] - np.median(C[:, off:off + span], axis=1, keepdims=True)
                d = np.abs(c - (qc[:span] - np.median(qc[:span]))[None]).mean(axis=1)
                csim = np.exp(-d / 2.5)
                o = O[:, off:off + span]
                inter = (o * qo[None, :span]).sum(axis=1)
                rsim = inter / ((o + qo[None, :span] - o * qo[None, :span]).sum(axis=1) + 1e-6)
                s = (0.6 * csim + 0.4 * rsim) * 100
                best = s if best is None else np.maximum(best, s)
            score = best
    else:
        score = np.full(N, 50.0, np.float32)
    srcs = np.array([it["src"] for it in items])
    mask = np.ones(N, bool)
    if src == "free":
        mask &= srcs != "song"
    elif src in ("song", "groove", "made"):
        mask &= srcs == src
    if style:
        sl = style.lower()
        mask &= np.array([sl in " ".join(it.get("tags", [])).lower() or sl in it["name"].lower() for it in items])
    if kind != "drums":
        mask &= np.array([it.get("mode") in (None, song_mode) or it["src"] != "made" for it in items])
        score = score + 5 * np.array([it.get("mode") == song_mode for it in items], np.float32)  # same mode as your song
    if ref_bpm:  # like the reference: a nearby tempo counts a little
        bp = np.array([it.get("bpm") or ref_bpm for it in items], np.float32)
        r = np.minimum(np.abs(bp - ref_bpm), np.abs(bp * 2 - ref_bpm), ) / ref_bpm
        score = score + 8 * np.exp(-r / 0.08)
    if ref_groove and kind == "drums":
        rg = np.zeros((3, STEPS), np.float32)
        for lane, key in ((0, "kick"), (1, "snare"), (2, "hh")):
            pat = (ref_groove.get(key) or "")[:16]
            for i, ch in enumerate(pat):
                if ch in "xg":
                    rg[lane, i] = rg[lane, i + 16] = 1 if ch == "x" else 0.5
        G = (F["grid"].astype(np.float32) > 0).astype(np.float32)
        inter = (G * (rg > 0)).sum(axis=(1, 2))
        union = (G + (rg > 0) - G * (rg > 0)).sum(axis=(1, 2)) + 1e-6
        score = score + 15 * inter / union
    score = np.where(mask, score, -1)
    if not query:
        rng = np.random.default_rng()
        score = np.where(mask, score + rng.random(N) * 10, -1)
    # variety: at most 2 per progression / song (the same chords in seven rhythms crowded everything else out)
    out, per = [], {}
    for i in np.argsort(-score)[: n * 20]:
        if score[i] < 0:
            break
        base = items[i]["name"].split(",")[0]
        if per.get(base, 0) >= 2:
            continue
        per[base] = per.get(base, 0) + 1
        out.append({"id": items[i]["id"], "name": items[i]["name"], "tags": items[i].get("tags", []), "src": items[i]["src"],
                    "bpm": items[i].get("bpm"), "score": round(float(min(100, score[i])), 1)})
        if len(out) == n:
            break
    return out


def get(pid: str) -> dict | None:
    kind = pid.split("-")[0]
    items, _ = lib(kind)
    i = int(pid.split("-")[1])
    return items[i] if 0 <= i < len(items) else None
