"""A song kit for producing in FL Studio (or any DAW): the user picks the sounds by ear, MouthMixer supplies the notes
and the recipe (2026-10-18: part-by-part recreation hit the limits of free samples and stem separation; this splits
the work instead). Writes listening/kits/<slug>/:
  index.html            the recipe: tempo, key, form with bar numbers and times, chords per section, the groove, each
                        part with what sound to look for, FL suggestions, a level to start from, and the reference clip
  midi/00_all_parts.mid every part as its own track (File > Import > MIDI file creates one channel per track)
  midi/NN_<part>.mid    one file per part (drag onto a channel), midi/chords.mid (the chord chart as block chords)
  audio/guide_mix.ogg   MouthMixer's own take of the song, audio/parts/NN_<part>.ogg (each part alone: mute it as
                        you replace it), audio/hooks/hook_N.ogg + midi/hooks/hook_N.mid (melody alternatives)
Usage: python tools/make_kit.py safety-off
"""
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pretty_midi

ROOT = Path(__file__).resolve().parents[1]
SONGS = Path.home() / "MouthMixer/songs"

# GM programs so the default import already sounds roughly right (FL plays them on its own GM-ish defaults)
GM = {"piano": 0, "epiano": 4, "guitar": 27, "bass": 33, "violins": 48, "cellos": 42, "trumpet": 56, "sax": 66,
      "brass": 61, "flute": 73, "organ": 16}

KITS = {
    "safety-off": {
        "song": "make-20261018-011145-39da", "version": 1, "title": "Safety Off (take A)",
        "reference": "Pull the Trigger (Persona 5)", "ref_clips": "../../pull-the-trigger/round2",
        "feel": ("146 BPM, <b>straight 8ths</b> (not swung), G minor. The whole band pushes slightly <b>ahead</b> of the beat "
                 "(about 10 ms): in FL, nudge the drums a hair early or leave the MIDI as it is (the timing is already in it)."),
        "groove": [("Kick", "x.gx..x...x...x.", "beat 1, the 16th before the 'and' of 1, then the 'and' of 2, 3 and 4"),
                   ("Snare", "....x..x.x..x..g", "2 and 4 loud, ghost notes about 17 dB quieter in between"),
                   ("Hi-hat", "x.x.x.x.x.g.x.g.", "8ths, accents on 1, the 'and' of 2 and 4")],
        # part name in the song -> (family, what to look for, FL suggestions, level vs the whole mix in the reference, clip)
        "parts": {
            "Drums": ("drums", "A live acoustic kit, tight and punchy: a round kick, a <b>rimshot</b> snare (crack, not boom), "
                      "a closed hat. Not an electronic kit.", "FPC with an acoustic kit, or any acoustic drum pack; the MIDI uses "
                      "General MIDI drum notes (36 kick, 38 snare, 42 hat, 51 ride, 49 crash, 47 tom)", -6.4, "drums_verse_1_original.ogg"),
            "Bass": ("bass", "A <b>fingered electric bass</b>, warm, busy, every note clear. Loud in this style (the second-loudest part).",
                     "FL's BooBass, or a sampled electric bass (FLEX bass presets)", -5.7, "bass_verse_1_original.ogg"),
            "Piano": ("piano", "A bright <b>acoustic grand</b> playing chords: stabs in the verse, fuller in the chorus.",
                      "FL Keys (grand piano preset), or any acoustic piano", -14.7, "piano_chorus_1_original.ogg"),
            "Strings (spiccato riff)": ("violins", "<b>Spiccato violins</b>: very short bouncing bow strokes, a busy rhythmic riff "
                                        "(18-20 notes a bar), not long notes.", "Spitfire LABS (free) or FLEX string presets: look "
                                        "for 'spiccato' or 'staccato strings'", -16.4, "strings_verse_1_original.ogg"),
            "Strings: cellos": ("cellos", "The same riff an octave or two down on <b>cellos</b>, also short strokes.",
                                "The same string library's cello/low strings staccato", -18.0, "strings_chorus_1_original.ogg"),
            "Hook: trumpet": ("trumpet", "A <b>very bright trumpet</b> (much brighter than a soft one): the intro hook, with the sax "
                              "section under it.", "FLEX brass presets; free brass is the weakest category, pick the brightest", -21.0,
                              "trumpet_intro_1_original.ogg"),
            "Hook: sax section": ("sax", "A <b>sax section</b> (several saxes together), tenor range, short punchy stabs.",
                                  "FLEX sax presets or any tenor sax", -20.9, "sax_intro_1_original.ogg"),
            "Horns: sax": ("sax", "Chorus stabs: the sax section in 3-note chords landing with the kick's accents.",
                           "Same sax as the hook", -21.0, "sax_chorus_1_original.ogg"),
            "Horns: trumpet": ("trumpet", "The trumpet on top of the chorus stabs.", "Same trumpet as the hook", -22.0,
                               "trumpet_chorus_1_original.ogg"),
            "Horns: pads": ("sax", "Held horn chords under the bridge (from ~2:15): soft, long, swelling.", "Same sax, played softer", -24.0, None),
            "Horns: fills": ("trumpet", "Short trumpet fills at the end of each bridge / last-chorus phrase.", "Same trumpet", -24.0, None),
            "Guitar": ("guitar", "A <b>clean</b> electric guitar, quiet, chord chops; louder in the choruses.",
                       "Any clean electric guitar; low priority (it's the quietest part)", -22.5, None),
            "Keys solo: piano": ("piano", "The keys solo (bars 73-80): the acoustic piano takes the melody.", "Same piano", -15.0, None),
            "Keys solo: electric piano": ("epiano", "Doubles the solo: a bell-like <b>electric piano</b> (Rhodes-like / FM).",
                                          "FL Keys electric piano presets, or Sytrus (FL's FM synth) e-piano presets", -18.7, None),
            "Lead: tenor sax": ("sax", "<b>The melody</b> (the part you liked in take A). In the real song a singer has it; here a "
                                "tenor sax plays it so you can hear the tune. Swap in any lead you like.", "A tenor sax, or try a "
                                "synth lead / e-piano to taste", -8.0, None),
        },
    },
}


def slugify(s):
    return "".join(c.lower() if c.isalnum() else "_" for c in s).strip("_").replace("__", "_")


def mmss(sec):
    return f"{int(sec // 60)}:{int(sec % 60):02d}"


def main(slug):
    K = KITS[slug]
    D = SONGS / K["song"]
    S = json.load(open(D / "song.json", encoding="utf-8"))
    v = S["versions"][K["version"]]
    mixer = json.load(open(D / f"mixer-v{K['version']}.json"))
    OUT = ROOT / "listening/kits" / slug
    if OUT.exists():  # empty it, but keep the folder (OneDrive or an open file pane can hold the folder itself)
        for f in sorted(OUT.rglob("*"), reverse=True):
            if f.is_file():
                f.unlink()
    for d in ("midi/hooks", "audio/parts", "audio/hooks"):
        (OUT / d).mkdir(parents=True, exist_ok=True)
    bpm, spb = v["bpm"], 60.0 / v["bpm"]
    secs = v["sections"]
    # ---- MIDI: all parts, one per part, the chord chart
    allpm = pretty_midi.PrettyMIDI(initial_tempo=bpm)
    allpm.time_signature_changes.append(pretty_midi.TimeSignature(4, 4, 0))
    rows = []
    for i, t in enumerate(v["tracks"]):
        fam, look, fl, lvl, clip = K["parts"].get(t["name"], ("piano", "", "", None, None))
        drums = fam == "drums"
        inst = pretty_midi.Instrument(program=0 if drums else GM.get(fam, 0), is_drum=drums, name=t["name"])
        for s, l, p, vel in t["notes"]:
            inst.notes.append(pretty_midi.Note(int(np.clip(vel, 1, 127)), int(p), s * spb, (s + max(l, 0.05)) * spb))
        allpm.instruments.append(inst)
        one = pretty_midi.PrettyMIDI(initial_tempo=bpm)
        one.time_signature_changes.append(pretty_midi.TimeSignature(4, 4, 0))
        one.instruments.append(inst)
        name = f"{i:02d}_{slugify(t['name'])}"
        one.write(str(OUT / "midi" / f"{name}.mid"))
        part = next((p for p in mixer["parts"] if p["name"] == t["name"]), None)
        stem = next(iter(sorted((D / "stems").glob(f"v{K['version']}-{part['id']}-*.ogg"))), None) if part else None
        if stem:
            shutil.copy(stem, OUT / "audio/parts" / f"{name}.ogg")
        played = sorted({s["name"] for s in secs for n in t["notes"][:: max(1, len(t["notes"]) // 400)]
                         if s["start"] * 4 <= n[0] < (s["start"] + s["bars"]) * 4}, key=lambda x: [s["name"] for s in secs].index(x))
        lo, hi = (min(n[2] for n in t["notes"]), max(n[2] for n in t["notes"])) if t["notes"] and not drums else (None, None)
        rows.append((name, t["name"], look, fl, lvl, clip, played, lo, hi, len(t["notes"]), part["pan"] if part else 0, bool(stem)))
    allpm.write(str(OUT / "midi" / "00_all_parts.mid"))
    # the part stems are float renders that can peak over full scale (drums 2.4x): one shared gain keeps them in
    # proportion and under 0 dBFS, so they don't distort in a DAW
    import soundfile as sf

    stems = sorted((OUT / "audio/parts").glob("*.ogg"))
    data = {f: sf.read(f) for f in stems}
    top = max((np.abs(y).max() for y, _ in data.values()), default=1.0)
    from mouthmixer.arrange.render import write_audio  # writes Vorbis in chunks (one long write can crash libsndfile)

    for f, (y, sr) in data.items():
        write_audio((y * (0.89 / top)).T.astype(np.float32), f)
    ch = pretty_midi.PrettyMIDI(initial_tempo=bpm)
    ci = pretty_midi.Instrument(program=0, name="Chords (reference)")
    for c in v["chords"]:
        root = 48 + (c["root"] - 0) % 12
        tones = {"min9": [0, 3, 7, 10, 14], "min7": [0, 3, 7, 10], "maj7": [0, 4, 7, 11], "maj9": [0, 4, 7, 11, 14],
                 "dom7": [0, 4, 7, 10], "dom7sus4": [0, 5, 7, 10], "dom9": [0, 4, 7, 10, 14], "min": [0, 3, 7], "maj": [0, 4, 7]}
        for iv in tones.get(c["quality"], [0, 4, 7]):
            ci.notes.append(pretty_midi.Note(70, root + iv, c["start"] * spb, (c["start"] + c["length"]) * spb - 0.02))
    ch.instruments.append(ci)
    ch.write(str(OUT / "midi" / "chords.mid"))
    shutil.copy(D / v["file"], OUT / "audio/guide_mix.ogg")
    # ---- the chord chart per section (two chords a bar)
    chart = []
    for s in secs:
        a, b = s["start"] * 4, (s["start"] + s["bars"]) * 4
        cs = [c["name"] for c in v["chords"] if a <= c["start"] < b]
        bars = [" ".join(cs[k:k + 2]) for k in range(0, len(cs), 2)]
        loop = bars
        for n in (2, 4, 8):  # the shortest repeating loop
            if len(bars) % n == 0 and bars == bars[:n] * (len(bars) // n):
                loop = bars[:n]
                break
        chart.append((s, loop, len(bars) // max(1, len(loop))))
    hooks = make_hooks(OUT, v, bpm)
    page(OUT, K, v, rows, chart, hooks)
    print("kit:", OUT, "|", len(rows), "parts |", len(hooks), "hooks")


def make_hooks(OUT, v, bpm):
    """Melody alternatives over the verse loop: the hook generator's eight-bar phrases (motif, answer, repeat, cadence),
    on a tenor sax over drums, bass and piano for 8 bars, plus the melody's MIDI on its own."""
    from mouthmixer.arrange import render, styles  # noqa: F401
    from mouthmixer.arrange.arranger import Track
    from mouthmixer.studio import hooks as H
    from mouthmixer.studio import refkit as K
    from mouthmixer.studio.production import build_song

    loop = ["Gm9|Gm7", "Cm9|Cm7", "Ebmaj7|Ebmaj9", "D7sus4|D7"]
    plan = K.Plan(bpm, 7, "minor", [("Hook", "verse", 8, 2)], {"verse": loop})
    out, seeds, seen = [], [], set()
    for seed in range(300, 600):  # six that differ: no rhythm twice, answers spread, a range of at least 3 steps
        t = H.make(seed)["traits"]
        if t["range (steps)"] < 3 or t["rhythm"] in {r for r, _ in seen} or sum(a == t["answer"] for _, a in seen) >= 2:
            continue
        seen.add((t["rhythm"], t["answer"]))
        seeds.append(seed)
        if len(seeds) == 6:
            break
    for i, seed in enumerate(seeds):
        h = H.make(seed)
        rng = np.random.default_rng(seed)
        drums = K.drums(plan, {2: {"kick": "x.gx..x...x...x.", "snare": ["....x..x.x..x..g"], "hat": "x.x.x.x.x.x.x.x."}}, rng, fills="")
        bass = K.bass(plan, {2: ["R.RR..R...R...R.", "R.RR..R...R.5.O."]}, lo=31, legato=0.6, rng=rng)[0]
        piano = K.comp(plan, {2: "x...x..x...x...."}, lo=55, hi=72, size=4, vel=64, rng=rng)
        mel = K.humanise(K.flourish(K.lengthen(K.fit(K.melody(plan, 0, h["text"], base=62, grid=0.25, vel=100), plan),
                                               max_gap=0.3, overlap=0.0), plan, rng), rng, 3)
        song = build_song("persona_city", bpm, 7, "minor", [("Hook", 0, 8)], plan.bars,
                          [Track("Drums", "drums", "kit:ptt", drums), Track("Bass", "bass", K.register("sfz:bass_finger@ptt"), bass),
                           Track("Piano", "comp", K.register("sfz:piano@cyn"), piano),
                           Track("Melody", "lead", K.register("legato:sfz:tenor_sax@ptt"), mel)], seed=seed)
        mix, _ = render.mix(song, rng, gains={"Drums": -2, "Bass": 0, "Piano": -6, "Melody": 2}, target_lufs=-13)
        name = f"hook_{i + 1}"
        render.write_audio(mix, OUT / "audio/hooks" / f"{name}.ogg")
        pm = pretty_midi.PrettyMIDI(initial_tempo=bpm)
        ins = pretty_midi.Instrument(program=GM["sax"], name=f"Melody {name}")
        for s, l, p, vel in mel:
            ins.notes.append(pretty_midi.Note(int(vel), int(p), s * 60 / bpm, (s + l) * 60 / bpm))
        pm.instruments.append(ins)
        pm.write(str(OUT / "midi/hooks" / f"{name}.mid"))
        out.append((name, h["traits"]))
        print(name, h["traits"], flush=True)
    return out


def page(OUT, K, v, rows, chart, hooks):
    bpm = v["bpm"]
    bar_s = 4 * 60 / bpm
    css = """<style>:root{--bg:#f6f4ef;--fg:#1d1c1a;--mut:#6b675f;--card:#fff;--line:#ddd8cc;--acc:#8a2d1f}
@media (prefers-color-scheme:dark){:root{--bg:#161513;--fg:#ece8df;--mut:#a39d91;--card:#201f1c;--line:#38352f;--acc:#e0846f}}
body{background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,sans-serif;margin:0}main{max-width:1050px;margin:0 auto;padding:24px 16px 60px}
h1{font-size:26px;margin:0 0 4px}h2{font-size:19px;margin:28px 0 8px;border-bottom:1px solid var(--line);padding-bottom:4px}
.mut{color:var(--mut)}table{border-collapse:collapse;width:100%;background:var(--card);font-size:14px}td,th{border:1px solid var(--line);padding:6px 8px;vertical-align:top;text-align:left}
code,.mono{font-family:ui-monospace,Consolas,monospace;font-size:13px}audio{display:block;width:230px;height:32px;margin-top:4px}
ol li{margin:4px 0}.box{background:var(--card);border:1px solid var(--line);padding:10px 14px;border-radius:6px}a{color:var(--acc)}</style>"""
    form = "".join(f"<tr><td>{s['name']}</td><td>{s['start'] + 1}-{s['start'] + s['bars']}</td><td>{mmss(s['start'] * bar_s)}</td>"
                   f"<td class='mono'>{' | '.join(loop)}</td><td>{'x' + str(rep) if rep > 1 else ''}</td></tr>" for s, loop, rep in chart)
    groove = "".join(f"<tr><td>{n}</td><td class='mono'>{p}</td><td>{d}</td></tr>" for n, p, d in K["groove"])
    order = sorted(rows, key=lambda r: -(r[4] if r[4] is not None else -99))
    parts = ""
    for name, pname, look, fl, lvl, clip, played, lo, hi, nn, pan, has_stem in rows:
        rng_txt = f"{pretty_midi.note_number_to_name(lo)}-{pretty_midi.note_number_to_name(hi)}" if lo is not None else "drum notes"
        ref = f"<br><span class='mut'>the original's {pname.split(':')[0].lower()} alone:</span><audio controls src='{K['ref_clips']}/{clip}'></audio>" if clip else ""
        mine = f"<audio controls src='audio/parts/{name}.ogg'></audio>" if has_stem else ""
        parts += (f"<tr><td><b>{pname}</b><br><code>midi/{name}.mid</code><br><span class='mut'>{nn} notes, {rng_txt}; plays in: "
                  f"{', '.join(played)}</span></td><td>{look}{ref}</td><td>{fl}</td>"
                  f"<td>{'' if lvl is None else f'{lvl:+.0f} dB'}<br><span class='mut'>pan {pan:+.2f}</span></td><td>{mine}</td><td></td></tr>")
    hk = "".join(f"<tr><td>{n}<audio controls src='audio/hooks/{n}.ogg'></audio><code>midi/hooks/{n}.mid</code></td>"
                 f"<td>{t['rhythm']} rhythm, {t['notes per bar']} notes a bar; bar 2: {t['answer']}; ending: {t['cadence']}; "
                 f"range {t['range (steps)']} steps{', a leap' if t['leaps'] else ''}</td><td></td></tr>" for n, t in hooks)
    loud = ", ".join(f"{r[1]} {r[4]:+.0f}" for r in order[:7] if r[4] is not None)
    html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{K['title']} kit</title>{css}</head><body><main>
<h1>{K['title']}: song kit</h1>
<p class="mut">Inspired by {K['reference']}. Everything you need to build it in FL Studio with sounds you pick by ear: the notes (MIDI),
the recipe, MouthMixer's own take as a guide, and the original's parts to match against. The trial: see how far you get in an hour,
then tell me which parts were easy, which sounds you couldn't find, and whether this beats the review rounds.</p>

<h2>1. Get it into FL Studio (about 5 minutes)</h2>
<ol>
<li>New project. Set the tempo to <b>{bpm:g}</b>.</li>
<li><b>File &gt; Import &gt; MIDI file</b>, choose <code>midi/00_all_parts.mid</code>. FL makes one channel per part, already named
(Drums, Bass, Piano, ...), and plays them on default sounds so you can hear the song straight away.</li>
<li>Drag <code>audio/guide_mix.ogg</code> into the playlist on its own track: that's MouthMixer's version, to compare against
(mute it when it gets in the way).</li>
<li>Now replace sounds one part at a time, <b>in the order of the table below</b> (loudest first: {loud}). For each: load an
instrument on that channel, play the bar ranges where it plays, listen to "the original's part alone", swap until it's close.</li>
<li>Rough levels: the dB column is how loud that part is against the whole song in the original. Drums and bass loud, piano
and strings in the middle, horns and guitar under.</li>
</ol>
<p class="mut">If you'd rather start from single parts: drag any <code>midi/NN_part.mid</code> onto a channel's piano roll.
<code>midi/chords.mid</code> is the chord chart as plain block chords, handy for writing your own parts.</p>

<h2>2. The song</h2>
<div class="box"><p>{K['feel']}</p>
<p>{v['bars']} bars, {mmss(v['bars'] * bar_s)}. Two chords per bar. Bar numbers below start at 1, as in FL.</p></div>
<table><tr><th>Section</th><th>Bars</th><th>Starts</th><th>Chords (one bar = two chords, the loop that repeats)</th><th>Loop plays</th></tr>{form}</table>
<h2>3. The groove (one bar, 16 steps: x = hit, g = quiet ghost, . = rest)</h2>
<p class="mut">Already in the drum MIDI; here so you can read it in FL's step sequencer.</p>
<table><tr><th>Drum</th><th>Pattern</th><th>What it does</th></tr>{groove}</table>

<h2>4. The parts</h2>
<table><tr><th>Part (MIDI file)</th><th>The sound to look for</th><th>Where to find it in FL</th><th>Level, pan</th><th>MouthMixer's version alone</th><th>Your note</th></tr>{parts}</table>

<h2>5. Melody alternatives</h2>
<p class="mut">The melody (Lead: tenor sax) is take A's, the one you liked. Six more for the verse, 8 bars each over the verse chords,
built from a motif, an answer, the motif again, and an ending. If one is catchier, drag its MIDI in instead. A word on each helps
me learn what you like.</p>
<table><tr><th>Listen / MIDI</th><th>What it tries</th><th>Your take</th></tr>{hk}</table>

<h2>6. What to tell me after the trial</h2>
<ul><li>Which parts were quick to get right, which sounds you couldn't find (I'll suggest specific free libraries).</li>
<li>Was the MIDI right? Wrong notes, too many notes, notes that should be held.</li>
<li>Time spent, and whether this is better than review rounds.</li></ul>
</main></body></html>"""
    (OUT / "index.html").write_text(html, encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
