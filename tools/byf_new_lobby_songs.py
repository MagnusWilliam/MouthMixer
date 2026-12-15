"""Boss Your Friends: three brand-new lobby loops (requests/BYF_new_lobby_songs_12-14.md), none of them a rework
of Scrapyard Lounge. Each starts on its hook in bar 1.
- lobbyBigTop "Big Top Strut": D minor swing, 132 BPM, 32 bars. Clarinet hook, muted trumpet, tuba, accordion.
- lobbyScrapline "Scrapline Funk": C dorian funk, 112 BPM, 28 bars. Bass riff hook, horn stabs, real brake drum
  and anvil (VCSL, CC0).
- lobbyDockNod "Dock Nod": F major laid-back hip-hop, 84 BPM, 20 bars. Marimba hook, rhodes, tenor sax.
All instruments are the sampled ones listed in INSTRUMENTS.md; no synth voices.
Usage: python tools/byf_new_lobby_songs.py
"""
import html
import json
import re
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

sys.argv = sys.argv[:1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import boss_your_friends_music as B  # noqa: E402  (renderer helpers; importing renders nothing)
from scipy.signal import resample_poly  # noqa: E402

from mouthmixer import config  # noqa: E402

C, SR = B.C, B.SR
OUT = Path(__file__).resolve().parents[1] / "listening" / "boss-your-friends-music-new"
STRUCK = config.home() / "instruments" / "VCSL" / "Idiophones" / "Struck Idiophones"
for name, pcs, root in (("Dm", [2, 5, 9], 2), ("Gm", [7, 10, 2], 7), ("A7", [9, 1, 4, 7], 9), ("Bb", [10, 2, 5], 10),
                        ("C7", [0, 4, 7, 10], 0), ("F", [5, 9, 0], 5), ("Cm7", [0, 3, 7, 10], 0),
                        ("F7", [5, 9, 0, 3], 5), ("Abmaj7", [8, 0, 3, 7], 8), ("G7", [7, 11, 2, 5], 7),
                        ("Bbmaj7", [10, 2, 5, 9], 10), ("Am7", [9, 0, 4, 7], 9), ("Gm7", [7, 10, 2, 5], 7),
                        ("Fmaj7", [5, 9, 0, 4], 5)):
    C.TONES[name], C.ROOT[name] = pcs, root


def nv(notes, vel=100, shift=0):
    return [(b, l, p + shift, vel) for b, l, p in notes]


def swing(notes, amt, grid=0.5):
    """Push every second `grid` step late."""
    return [(n[0] + (amt if abs(n[0] / grid % 2 - 1) < 1e-6 else 0),) + tuple(n[1:]) for n in notes]


def at(notes, bar):
    return B.at(notes, bar * 4)


def scrap(folder, pattern, decay, name):
    """Real struck-metal one-shots (round robin), damped to `decay` seconds so they read as scrap, not as bells."""
    files = sorted((STRUCK / folder).glob(pattern))
    if not files:
        raise SystemExit(f"no samples: {STRUCK / folder / pattern}")
    hits = []
    for f in files:
        y, sr = sf.read(str(f), always_2d=True)
        y = resample_poly(y, SR, sr, axis=0).T if sr != SR else y.T
        first = int(np.argmax(np.abs(y).max(0) > 0.05 * np.abs(y).max()))
        y = y[:, max(0, first - 40):][:, : int(decay * 4 * SR)].astype(np.float32)
        y = y * np.exp(-np.arange(y.shape[1]) / SR / decay).astype(np.float32) / (np.abs(y).max() + 1e-9)
        hits.append(np.vstack([y, y]) if y.shape[0] == 1 else y)

    def play(ns, total):
        out = np.zeros((2, int(total * SR)), np.float32)
        for k, (t, l, p, v) in enumerate(ns):
            x, i = hits[k % len(hits)], int(t * SR)
            m = min(x.shape[1], out.shape[1] - i)
            if m > 0:
                out[:, i:i + m] += x[:, :m] * (v / 127)
        return out

    play.__name__ = name
    return play


def chop(prog, offs, low=57, ln=.2, vel=80, voices=3):
    return [(st + k, ln, p, vel) for st, length, n in C.chords_at(prog) for k in offs if k < length
            for p in C.voicing(n, 0, low)[-voices:]]


# ---- 1. Big Top Strut: D minor swing
HOOK1 = [  # 4 bars: a chromatic wind-up, a jump, a cheeky answer
    (0, .5, 74), (.5, .5, 73), (1, .5, 74), (1.5, .5, 77), (2, 1, 81), (3, .5, 77), (3.5, .5, 74),
    (4, .5, 76), (4.5, .5, 75), (5, .5, 76), (5.5, .5, 79), (6, 1.5, 82), (7.5, .5, 81),
    (8, .5, 81), (8.5, .5, 79), (9, .5, 77), (9.5, .5, 76), (10, .5, 77), (10.5, 1, 74), (11.5, .5, 70),
    (12, 1, 73), (13, .5, 76), (13.5, .5, 79), (14, .5, 77), (14.5, 1, 74)]
BRIDGE1 = [  # 8 bars over Gm Dm A7 Dm | Gm C7 F A7: long calls, quick answers
    (0, 1.5, 82), (1.5, .5, 79), (2, 1.5, 74), (4, .5, 77), (4.5, .5, 81), (5, 2, 77),
    (8, 1.5, 79), (9.5, .5, 76), (10, 1.5, 73), (12, .5, 74), (12.5, .5, 77), (13, 2, 81),
    (16, 1.5, 82), (17.5, .5, 81), (18, 1.5, 79), (20, .5, 76), (20.5, .5, 79), (21, 2, 82),
    (24, 1, 81), (25, .5, 77), (25.5, .5, 72), (26, 1.5, 77),
    (28, .5, 73), (28.5, .5, 76), (29, .5, 79), (29.5, .5, 82), (30, .5, 81), (30.5, .5, 79), (31, .5, 76), (31.5, .5, 73)]
ANSWER1 = [(3, .3, 69), (3.5, .5, 69), (7, .3, 70), (7.5, .5, 70)]


def big_top():
    a = ["Dm", "Dm", "Gm", "A7", "Dm", "Bb", "A7", "Dm"]
    b = ["Gm", "Dm", "A7", "Dm", "Gm", "C7", "F", "A7"]
    prog = a + a + b + a
    hook2 = HOOK1 + B.at(HOOK1, 16)
    s = lambda x: swing(x, .16)  # noqa: E731
    tuba, drums, block = [], [], []
    for bar, (st, _, n) in enumerate(C.chords_at(prog)):
        r = 38 + (C.ROOT[n] - 2) % 12
        r = r - 12 if r > 45 else r
        tuba += [(st, .6, r, 108), (st + 2, .6, r + 7 if r + 7 <= 48 else r - 5, 96)]
        if bar % 8 == 7:
            tuba += [(st + 3, .4, r + 4, 90), (st + 3.5, .4, r + 6, 96)]
        drums += [(st, .2, 36, 82), (st + 2, .2, 36, 74), (st + 1, .2, 38, 84), (st + 3, .2, 38, 90)]
        drums += [(st + k, .1, 51, v) for k, v in ((0, 70), (1, 84), (1.5, 54), (2, 70), (3, 84), (3.5, 54))]
        if bar % 8 == 0:
            drums += [(st, 1, 49, 76)]
        if bar % 8 == 7:
            drums += [(st + 2 + k * .5, .1, 38, 62 + 12 * k) for k in range(4)]
        if bar % 4 == 1:
            block += [(st + 2.5, .1, 76, 90), (st + 3, .1, 76, 70)]
    return (132, len(prog) * 4, [
        ("sfz:clarinet", s(nv(hook2, 104) + at(nv(hook2, 108), 8) + at(nv(hook2, 110), 24)), -6),
        ("sfz:trumpet_harmon", s(at(nv(hook2, 88, -12), 8) + at(nv(hook2, 92, -12), 24)), -13),
        ("sfz:trumpet", s(at(nv(BRIDGE1, 100), 16)), -9),
        ("sfz:clarinet", s(at(nv(ANSWER1, 82), 18) + at(nv(ANSWER1, 82), 20)), -13),
        ("sfz:tuba_stac", s(tuba), -4),
        ("sfz:accordion", s(chop(prog, (1, 3), 57, .35, 74)), -13),
        ("sfz:hollow_stac", s(chop(prog, (0, 1, 2, 3), 50, .25, 68)), -15),
        ("sfz:trombone_stac", s(at(chop(a, (2.5,), 53, .4, 100), 24)), -14),
        ("kit:cozy", s(block), -11),
        ("kit:muldjord", s(drums), -3)],
        "Fairground swing: a cheeky clarinet hook over tuba oom-pah, accordion and guitar chunks; "
        "muted trumpet joins the second time, open trumpet takes the middle.", "D minor")


# ---- 2. Scrapline Funk: C dorian
RIFF = [  # 2 bars, the hook: (beat, length, pitch)
    (0, .4, 36), (.75, .2, 36), (1, .25, 48), (1.5, .4, 46), (2.25, .25, 43), (2.5, .4, 46), (3, .25, 48), (3.5, .4, 39),
    (4, .4, 41), (4.75, .2, 41), (5, .25, 53), (5.5, .4, 51), (6.25, .25, 48), (6.5, .25, 46), (6.75, .25, 45),
    (7, .25, 43), (7.5, .4, 34)]
STABS = [(1.75, .2), (3.75, .2), (5.75, .2), (7, .2), (7.5, .6)]
SAXB = [  # 8 bars over Cm7 F7 | Abmaj7 G7: the sax sings over the riff's answer
    (0, 1.5, 75), (1.5, .5, 72), (2, 1, 70), (3, .5, 72), (3.5, 1.5, 75), (5.5, .5, 77), (6, 1.5, 72),
    (8, 1.5, 79), (9.5, .5, 75), (10, 1, 72), (11, .5, 75), (11.5, 1.5, 77), (13.5, .5, 74), (14, 1.5, 71),
    (16, 1.5, 75), (17.5, .5, 72), (18, 1, 70), (19, .5, 72), (19.5, 1.5, 75), (21.5, .5, 77), (22, 1.5, 77),
    (24, 1.5, 79), (25.5, .5, 77), (26, 2, 75), (28, .75, 77), (28.75, .75, 74), (29.5, .5, 71), (30, 1.5, 67)]


def scrapline():
    a, b = ["Cm7", "F7"] * 4, ["Cm7", "F7", "Abmaj7", "G7"] * 2
    prog = a + b + a + ["Cm7", "F7", "Abmaj7", "G7"]
    bass, stab, drums, brake, anvil, clap = [], [], [], [], [], []
    for bar, chord in enumerate(prog):
        o = bar * 4
        if chord in ("Cm7", "F7"):
            half = [n for n in RIFF if (n[0] >= 4) == (chord == "F7")]
            bass += [(o + t % 4, l, p, 118 if p >= 46 else 104) for t, l, p in half]
        else:
            r = 32 if chord == "Abmaj7" else 31
            bass += [(o + t, l, r + d, 108) for t, l, d in
                     ((0, .4, 0), (.75, .2, 0), (1.5, .4, 12), (2.5, .4, 7), (3, .25, 10), (3.5, .4, 12))]
        ps = C.voicing(chord, 0, 58)[-3:]
        stab += [(o + t % 4, l, p, 112) for t, l in STABS if (t >= 4) == bool(bar % 2) for p in ps]
        last = bar % 4 == 3
        drums += [(o, .2, 36, 116), (o + .75, .2, 36, 72), (o + 2.5, .2, 36, 104), (o + 1, .2, 38, 112),
                  (o + 3, .2, 38, 116), (o + 1.75, .1, 38, 38), (o + 2.25, .1, 38, 34)]
        drums += [(o + k * .25, .1, 42, (88, 48, 70, 52)[k % 4]) for k in range(16 if not last else 14)]
        if last:
            drums += [(o + 3.5, .4, 46, 92)]
        if bar % 8 == 0:
            drums += [(o, 1, 49, 82)]
        brake += [(o + .5, .1, 60, 90), (o + 2, .1, 60, 112)] + ([(o + 3.25, .1, 60, 70)] if bar % 2 else [])
        if last:
            anvil += [(o + 3.5, .1, 60, 92), (o + 3.75, .1, 60, 110)]
        if bar >= 8:
            clap += [(o + 1, .1, 39, 96), (o + 3, .1, 39, 100)]
    s = lambda x: swing(x, .04, .25)  # noqa: E731
    return (112, len(prog) * 4, [
        ("sfz:swagbass", s(bass), -3),
        ("sfz:trumpet_stac", s(stab), -11),
        ("sfz:trombone_stac", s([(t, l, p - 12, v) for t, l, p, v in stab]), -10),
        ("sfz:weresax", s(at(nv(SAXB, 104), 8) + at(nv(SAXB[:12], 100), 24)), -7),
        ("sfz:hollow_stac", s(chop(prog, (.5, 1.25, 2.75, 3.5), 60, .15, 76)), -13),
        ("sfz:rhodes", at(chop(b, (0,), 55, 3.5, 60, 4), 8), -16),
        (scrap("Brake Drum", "BrakeDrum1_Hammer*.wav", .09, "brake_drum"), s(brake), -12),
        (scrap("Anvil", "Anvil_Hit1*.wav", .12, "anvil"), s(anvil), -13),
        ("kit:cozy", s(clap), -12),
        ("kit:disco", s(drums), 0)],
        "Scrap-yard funk: a bouncing bass riff is the hook, brass stabs answer it, a real brake drum and anvil "
        "keep time, and a sax sings in the middle.", "C dorian")


# ---- 3. Dock Nod: F major hip-hop
NOD = [  # 4 bars over Bbmaj7 Am7 Gm7 C7: the same three-note "nod", stepping down, then a turn
    (0, .5, 74), (.75, .5, 77), (1.5, 1, 81), (3, .5, 79), (3.5, .5, 77),
    (4, .5, 72), (4.75, .5, 76), (5.5, 1.5, 79),
    (8, .5, 70), (8.75, .5, 74), (9.5, 1, 77), (11, .5, 76), (11.5, .5, 74),
    (12, .75, 76), (12.75, .75, 72), (13.5, .5, 70), (14, .5, 72), (14.5, 1, 69)]
SAXC = [  # 8 bars, long breaths
    (0, 3, 69), (3, 1, 70), (4, 3.5, 67), (8, 3, 65), (11, 1, 67), (12, 3.5, 64),
    (16, 2, 69), (18, 2, 74), (20, 3.5, 72), (24, 2, 70), (26, 2, 74), (28, 1.5, 72), (29.5, 2, 70)]


def dock_nod():
    four = ["Bbmaj7", "Am7", "Gm7", "C7"]
    prog = four * 5
    hook = [n for k in range(5) for n in B.at(NOD, k * 16)]
    bass, drums, shaker, keys = [], [], [], []
    for bar, (st, _, n) in enumerate(C.chords_at(prog)):
        r = 34 + (C.ROOT[n] - 10) % 12
        r = r - 12 if r > 39 else r
        bass += [(st, 1.2, r, 108), (st + 1.75, .2, r, 66), (st + 2.5, .8, r + 7, 94), (st + 3.5, .4, r + 12, 82)]
        drums += [(st, .2, 36, 112), (st + 1.75, .2, 36, 78), (st + 2.25, .2, 36, 96), (st + 1, .2, 38, 108),
                  (st + 3, .2, 38, 112)]
        drums += [(st + k * .5, .1, 42, 76 if k % 2 == 0 else 50) for k in range(8)]
        if bar % 4 == 3:
            drums += [(st + 3.75, .1, 38, 50), (st + 3.5, .2, 36, 80)]
        shaker += [(st + k * .25, .1, 82, (40, 56, 80, 52)[k % 4]) for k in range(16)]
        ps = C.voicing(n, 0, 55)[-4:]
        keys += [(st + .03 * i, 2.3, p, 66) for i, p in enumerate(ps)]
        keys += [(st + 2.5 + .02 * i, 1.2, p, 54) for i, p in enumerate(ps)]
    s = lambda x: swing(x, .08, .25)  # noqa: E731  (lazy sixteenths)
    low = [x for x in hook if x[0] < 32 or x[0] >= 64]  # the hook steps back for the sax in bars 9-16
    echo = [x for x in hook if 32 <= x[0] < 64]
    return (84, len(prog) * 4, [
        ("sfz:marimba", s(nv(low, 108)), -5),
        ("sfz:marimba", s(nv(echo, 76)), -12),
        ("sfz:vibraphone", s(nv([x for x in hook if 16 <= x[0] < 32 or x[0] >= 64], 80, -12)), -13),
        ("sfz:tenor_sax", at(nv(SAXC, 92, -12), 8), -8),
        ("sfz:rhodes", keys, -10),
        ("sfz:bass_finger", s(bass), -5),
        ("kit:cozy", s(shaker), -17),
        ("kit:break", s(drums), -1)],
        "Laid-back hip-hop: a marimba 'nod' hook over warm rhodes chords and a dusty break; a tenor sax "
        "drifts in for the middle.", "F major")


SONGS = (("lobbyBigTop", "Big Top Strut", big_top), ("lobbyScrapline", "Scrapline Funk", scrapline),
         ("lobbyDockNod", "Dock Nod", dock_nod))


def page(rows):
    cur = "../boss-your-friends/musicLobby.ogg"
    cards = [f'<section><h2>Today\'s song: Scrapyard Lounge</h2><p>The loop shipping now, for comparison.</p>'
             f'<audio controls loop preload="metadata" src="{cur}"></audio></section>']
    for r in rows:
        radios = "".join(f'<label><input type="radio" name="{r["name"]}" value="{v}"> {v}</label>'
                         for v in ("keep", "maybe", "no"))
        cards.append(f'<section class="song" data-title="{html.escape(r["title"])}"><h2>{html.escape(r["title"])}</h2>'
                     f'<p>{html.escape(r["desc"])}<br><small>{r["bpm"]} BPM, {r["key"]}, {r["seconds"]} s loop</small></p>'
                     f'<audio controls loop preload="metadata" src="{r["name"]}.ogg"></audio><div>{radios}</div></section>')
    out = ('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
           '<title>New lobby songs</title><style>body{font:16px/1.5 system-ui;max-width:640px;margin:24px auto;'
           'padding:0 16px;color-scheme:light dark}section{border-top:1px solid #8886;padding:8px 0 16px}'
           'h2{margin:8px 0;font-size:1.1em}audio,textarea{width:100%}label{margin-right:16px}button{font:inherit}'
           '</style><h1>Three new lobby songs</h1>' + "".join(cards) +
           '<section><button id="copy">copy my notes</button><p><textarea id="out" rows="5" '
           'placeholder="anything else to say goes here"></textarea></p></section>'
           '<script>document.getElementById("copy").addEventListener("click", () => {'
           'const box = document.getElementById("out");'
           'const lines = [...document.querySelectorAll(".song")].map(s => s.dataset.title + ": " + '
           '(s.querySelector("input:checked")?.value ?? "not rated"));'
           'const extra = box.value.split("\\n").filter(l => l && !lines.some(x => x.split(":")[0] === l.split(":")[0]));'
           'box.value = [...lines, ...extra].join("\\n"); box.select();'
           'navigator.clipboard?.writeText(box.value).catch(() => document.execCommand("copy"));'
           'if (!navigator.clipboard) document.execCommand("copy");});</script>')
    (OUT / "index.html").write_text(out, encoding="utf-8")
    for src in re.findall(r'<audio[^>]* src="([^"]+)"', out):
        assert (OUT / src).is_file(), f"missing {src}"


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for name, title, song in SONGS:
        bpm, beats, parts, desc, key = song()
        y = B.render_loop(parts, bpm, beats)
        path = OUT / f"{name}.ogg"
        B.write_audio(y, path)
        C.midi(parts, bpm, 4, OUT / f"{name}.mid")
        _, peak, jump = C.check(y, True)
        row = {"name": name, "title": title, "kind": "music", "bpm": bpm, "key": key,
               "seconds": round(y.shape[1] / SR, 3), "samples": int(y.shape[1]), "loop": True, "loop_jump": jump,
               "loop_jump_ogg": B.ogg_jump(path), "lufs": round(float(B.loudness(y)), 1), "peak_db": peak,
               "desc": desc}
        rows.append(row)
        per = [20 * np.log10(np.sqrt(np.mean(y[:, i * SR:(i + 2) * SR] ** 2)) + 1e-9) for i in range(0, 20, 2)]
        print(name, {k: row[k] for k in ("seconds", "lufs", "peak_db", "loop_jump", "loop_jump_ogg")})
        print("  rms per 2 s, first 20 s:", [round(float(v), 1) for v in per])
    (OUT / "info.json").write_text(json.dumps(rows, indent=1, default=float), encoding="utf-8")
    page(rows)
    print("wrote", OUT)
