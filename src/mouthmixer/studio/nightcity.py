"""Night-city funk songs built from the Color Your Night dissection (PERSONA_PRODUCTION 11-12), one recipe per song.

The form follows the reference's sequence (the user: "make sure your songs follow the proper sequences... I can't tell
where the rap part is supposed to be"): an instrumental hook; verse 1 is a RAP (low, the reference's ~Bb2); verse 1b
and the choruses are sung; an instrumental where the piano takes the hook up high; a breakdown that is the second RAP
(bass out); verse 2; two choruses, the last with a high keys figure; the hook again to close. In the instrumental takes
the rap sections leave the lead's space open; in the vocal takes ("V") a guide voice sings the melody and raps a flow
there. Every part plays as measured: kit:cyn's groove with its ghost notes, the click-free finger bass busy in verses
and relaxed in choruses, an acoustic piano back part, the lead with flair at phrase ends (refkit.flourish), answers
in the gaps, a clean guitar played as one guitar (gtrm:), and, per recipe, a horn section or a spiccato string riff (the
Pull the Trigger findings).
"""

from __future__ import annotations

import numpy as np

from . import refkit as K
from .refsongs import T

FORM = [("Intro", "intro", 8, 2), ("Verse 1 (rap)", "rap", 8, 1), ("Verse 1b", "verse", 8, 2), ("Chorus 1", "chorus", 8, 3),
        ("Instrumental", "solo", 8, 3), ("Breakdown (rap)", "break", 8, 1), ("Verse 2", "verse", 8, 2),
        ("Chorus 2", "chorus", 8, 3), ("Chorus 3", "chorus", 8, 3), ("Outro", "outro", 8, 2)]
GROOVE = {"kick": "x......xx.x....x", "snare": ["....x....g..x...", "....x....g..xh.."], "hat": "x.x.x.xxx.x.xxo."}


def _in(plan, n, kinds) -> bool:
    return plan.sec_at(int(n[0] // 4)).kind in kinds


def build(r: dict, variant: str = "A", seed: int = 2):
    """`r`: a recipe (see RECIPES). `variant`: "A" / "B" (which lead), + "V" for the suggested vocal."""
    rng = np.random.default_rng(seed)
    vocal, take = variant.endswith("V"), variant[0]
    progs = {"intro": r["verse"], "rap": r["verse"], "verse": r["verse"], "chorus": r["chorus"], "solo": r["verse"],
             "break": r["verse"], "outro": r["verse"]}
    plan = K.Plan(r["bpm"], r["tonic"], "minor", FORM, progs, swing16=r.get("swing16", 0.62))
    groove = r.get("groove", GROOVE)
    kit = {1: groove, 2: groove, 3: groove, "outro": {"kick": "x.......x.......", "snare": "....x.......x...",
                                                     "hat": "x.x.x.x.x.x.x.x."}}
    drums = K.drums(plan, kit, rng, fills="")
    hats = {K.DRUM["hat"], K.DRUM["open"], K.DRUM["pedal"]}  # kit:cyn reads velocity as dB: hats up to their level
    drums = [(s, 0.75 if k == K.DRUM["open"] else l, k, min(127, v + 22) if k in hats else v) for s, l, k, v in drums]
    busy = ["R..R.ROR.RO.R.R.", "R..R.RRO.R5.R.OA"]
    bass_v, _ = K.bass(plan, {1: busy, 2: busy, 3: busy}, lo=r["bass_lo"], legato=0.7, rng=rng)
    bass_c, _ = K.bass(plan, {3: ["R...R..5R...R.O.", "R...R..5R..OR..A"]}, lo=r["bass_lo"] - 2, legato=0.8, rng=rng)
    bass = [n for n in bass_v if not _in(plan, n, ("chorus", "break"))] + [n for n in bass_c if _in(plan, n, ("chorus",))]
    piano = K.comp(plan, {"intro": "x-------x-------", "rap": "x-------x-------", "verse": "x-------x-------",
                          "chorus": ["x-----x---x--x--", "x--x--x---x-----"], "break": "x-------x-------",
                          "outro": "x-------x-------", "solo": "x-------x-------"},
                   lo=r["piano_lo"], hi=r["piano_lo"] + 18, size=4, vel=70, rng=rng, pedal=True)

    def tune(texts, kinds, base, vel):
        return K.fit([n for s in plan.secs if s.kind in kinds for k, bar in enumerate(range(0, s.bars, 4))
                      for n in K.melody(plan, s.start + bar, texts[k % len(texts)], base=base, grid=0.25, vel=vel)], plan)

    lead_v, lead_c = tune(r["verse_tune"], ("verse",), r["lead_base"], 96), tune(r["chorus_tune"], ("chorus",), r["lead_base"], 100)
    lead = K.humanise(K.flourish(K.lengthen(lead_v + lead_c, max_gap=0.4, overlap=0.0), plan, rng), rng, 4)
    hook = K.humanise(K.lengthen(tune([r["hook"]], ("intro", "outro"), r["hook_base"], 100), max_gap=2.0, overlap=0.0), rng, 3)
    solo = K.humanise(K.flourish(K.lengthen(tune([r["hook"]], ("solo",), r["hook_base"] + 12, 108), max_gap=1.0,
                                            overlap=0.05), plan, rng), rng, 4)
    answers = K.fit([n for s in plan.secs if s.kind == "chorus" for bar in range(1, s.bars, 2)
                     for n in K.melody(plan, s.start + bar, r["answer"], base=r["lead_base"], grid=0.25, vel=88)], plan)
    high = K.fit([n for s in plan.secs if s.name == "Chorus 3" for bar in range(s.bars)
                  for n in K.melody(plan, s.start + bar, r["high"], base=r["lead_base"], grid=0.25, vel=84)], plan)
    # the guitar: a strummed part or a picked riff (a recipe's choice), clean and mono, from verse 1b on
    if r.get("guitar_riff"):
        gtr = K.humanise(tune([r["guitar_riff"]], ("verse", "chorus", "intro", "outro"), r["guitar_base"], 92), rng, 4)
    else:
        gtr = [n for n in K.comp(plan, {"verse": ["..x...x...x..x..", "..x...x.x.x....."], "chorus": ["..x...x...x..x..", "..x.x.x...x..x.."],
                                        "outro": "..x...x...x..x.."}, lo=56, hi=69, size=4, vel=86, short=0.16, rng=rng)]
    high_layer = [(s, 0.22, p + (12 if k % 2 == 0 else 19), max(40, v - 30)) for k, (s, l, p, v) in enumerate(lead_c) if l >= 0.75]
    lead_inst = r["leads"][take]
    answer_inst = r["answers"][take]
    tracks = [T("Drums", "drums", "kit:cyn", drums), T("Bass", "bass", "sfz:bass_finger@cyn_heavy", bass),
              T("Piano", "comp", "sfz:piano@cyn", [n for n in piano if not _in(plan, n, ("solo",))] +
                [n for n in piano if _in(plan, n, ("solo",))], pan=-0.12),
              T("Piano solo", "counter", "sfz:piano@cyn", solo, pan=-0.05),
              T("Hook: " + r["hook_name"], "counter", r["hook_inst"], hook, pan=0.1),
              T("Answers", "counter", answer_inst, answers, pan=-0.2),
              T("High keys", "counter", "synth:epiano_cyn", high, pan=0.25),
              T("Piano high layer", "counter", "sfz:piano@cyn", high_layer, pan=0.15),
              T("Guitar", "comp", "gtrm:sfz:hollow_dry", gtr, pan=0.35)]
    if vocal:
        guide = [(s, l, p - 12, v) for s, l, p, v in lead] + K.rap_flow(plan, base=r.get("rap_base", 46), rng=rng)
        tracks += [T("Suggested vocal (guide, with rap)", "lead", "synth:vocal_guide", guide),
                   T("Lead under the vocal", "counter", lead_inst, lead, pan=0.05)]
    else:
        tracks.append(T("Lead: " + r["lead_names"][take], "lead", lead_inst, lead))
    # Pull the Trigger's sections, where a recipe asks: horn stabs with the kick's accents (1, the "and" of 2, the "and"
    # of 4) in the hook and choruses; a short spiccato string riff in the choruses
    if r.get("horns"):
        stabs = K.comp(plan, {"chorus": "s.....s.......s.", "intro": "s.....s.......s.", "outro": "s.....s.......s."},
                       lo=58, hi=74, size=3, vel=100, short=0.3, rng=rng)
        top = [(s, l, p + 12, v) for s, l, p, v in stabs if p == max(q for t, _, q, _ in stabs if abs(t - s) < 0.05)]
        tracks.append(T("Horns: sax", "counter", "sfz:tenor_sax", stabs, pan=-0.3))
        if r.get("horn_trumpet", True):
            tracks.append(T("Horns: trumpet", "counter", "sfz:trumpet_ff", top, pan=0.3))
    if r.get("strings_riff"):
        riff = K.comp(plan, {"chorus": ".x..x..x.x..x..x", "solo": ".x..x..x.x..x..x"}, lo=55, hi=79, size=2, vel=90,
                      short=0.14, rng=rng)
        tracks.append(T("Strings (spiccato riff)", "comp", "sfz:violins_spic", riff, pan=0.2))
    # a proper intro (the user: Color Your Night "comes in with their melody, and then brings in the drums and other
    # instruments after a short moment"): the hook alone over a soft bed for the first bars, the band entering after
    solo_bars = r.get("intro_solo_bars", 2)
    for t in tracks:
        if t.role in ("drums", "bass") or t.name in ("Guitar", "Strings (spiccato riff)", "Horns: sax", "Horns: trumpet"):
            t.notes = [n for n in t.notes if n[0] >= solo_bars * 4]
        elif t.name == "Piano":  # the bed: the low piano, softer
            t.notes = [(s_, l_, p_, v_ - 14) if s_ < solo_bars * 4 else (s_, l_, p_, v_) for s_, l_, p_, v_ in t.notes]
    cats = {"Drums": "drums", "Bass": "bass", "Piano": "piano", "Piano solo": "piano", "Piano high layer": "piano",
            "Guitar": "guitar", "Suggested vocal (guide, with rap)": "lead"}
    cats.update({t.name: "lead" for t in tracks if t.name.startswith("Lead: ")})
    gains = {"High keys": -4, "Answers": -2, "Piano solo": 4, "Piano high layer": -14, "Lead under the vocal": -7,
             "Horns: sax": -4, "Horns: trumpet": -6, "Strings (spiccato riff)": -6}  # guitar: refsongs.TRIMS
    return plan, tracks, gains, cats


EP, FL, ORG, PNO = "synth:epiano_cyn", "legato:sfz:flute", "synth:organ_cyn@cyn", "sfz:piano@cyn"
RECIPES = {
    # 0. the first one (its hook, melodies and chords kept; now in the reference's sequence, with rap sections and flair)
    "paint_the_city": {
        "title": "Paint the City", "inspired": "Color Your Night (Persona 5 Royal)", "bpm": 95.7, "tonic": 10, "bass_lo": 29,
        "piano_lo": 46, "lead_base": 70, "hook_base": 60, "hook_name": "organ",
        "verse": ["Bbm9|Db6", "Abm7|Eb7sus4", "Gbmaj7|Fm7", "Ebm7|F7"], "chorus": ["Gbmaj7|Fm7", "Ebm7|Ab7", "Dbmaj7|Bbm7", "Cm7b5|F7"],
        "hook": ("3' - - - - - . 2' 1' - - - . . 7 1' | 2' - - - - - . 1' 7 - - - . . 5 7 | "
                 "1' - - - - - . 7 6 - - - . . 5 6 | 7 - - - 5 - - - #7 - - - . . 2' 3'"),
        "hook_inst": ORG,
        "verse_tune": [". . 5 . 1' . 7 . 5 - - . 4 . 3 . | 4 . 5 . 3 - - - - - . . . . . . | "
                       ". . 5 . 1' . 7 . 5 - - . 3' . 2' . | 1' - - - 7 . 6 . 5 - - - . . . .",
                       ". . 5 . 1' . 7 . 5 - - . 4 . 3 . | 4 . 5 . 6 - 5 . 4 - 3 - . . . . | "
                       ". . 3 . 4 . 5 . 6 - 5 . 4 . 3 . | 2 - - - 1 - - - #7, - - - . . . ."],
        "chorus_tune": ["3' - - . 2' . 1' . 2' - - - . . 1' 2' | 3' - - . 2' . 1' . 7 - - - . . 5 6 | "
                        "1' - - . 7 . 6 . 7 - - . 1' . 2' . | 3' - - - 2' - - - . . . . . . . .",
                        "3' - - . 2' . 1' . 2' - - - . . 1' 2' | 3' - - . 2' . 1' . 7 - - - . . 5 6 | "
                        "1' - - . 7 . 6 . 5 - - . 6 . #7 . | 1' - - - - - - - . . . . . . . ."],
        "answer": ". . . . . . . . . . 3 . 4 . 5 .", "high": ". . 7 . 5' . . . . . 7 . 5' . . .",
        "leads": {"A": EP, "B": FL}, "lead_names": {"A": "electric piano", "B": "flute"}, "answers": {"A": FL, "B": EP}},
    # 1. the guitar's turn: a picked riff is the hook (the dissection's verse guitar, a single-note line), F minor
    "neon_undertow": {
        "title": "Neon Undertow", "inspired": "Color Your Night (Persona 5 Royal)", "bpm": 94.0, "tonic": 5, "bass_lo": 29,
        "piano_lo": 48, "lead_base": 65, "hook_base": 60, "guitar_base": 60, "hook_name": "organ (guitar riff under it)",
        "verse": ["Fm9|Ab6", "Dbmaj7|C7sus4", "Bbm7|Eb7", "Abmaj7|C7"],
        "chorus": ["Dbmaj7|Cm7", "Bbm7|Eb7", "Abmaj7|Fm7", "Dbmaj7|C7"],
        "hook": "1 . 3 . 4 . 5 . 7 . 5 . 4 . 3 . | 1 - - - . . 7, . 1 . 3 . . . . . | 1 . 3 . 4 . 5 . 1' . 7 . 5 . 4 . | 5 - - - 4 - 3 - . . . . . . . .",
        "hook_inst": ORG,  # the organ sets the melody (the user's note on Color Your Night); the guitar riff colours under it
        "guitar_riff": "1 . . 3 . 4 . . 5 . . 4 . 3 . . | 1 . . 7, . 1 . . 3 . . . . . . . | 1 . . 3 . 4 . . 5 . . 7 . 1' . . | 5 . . 4 . 3 . . 1 . . . . . . .",
        "verse_tune": [". . 1 . 3 . 4 . 5 - - - 4 . 3 . | 1 - - - . . . . . . . . . . . . | . . 1 . 3 . 4 . 5 - - - 7 . 1' . | 7 - 5 - 4 - - - . . . . . . . .",
                       ". . 1 . 3 . 4 . 5 - - - 4 . 3 . | 4 - 3 - 1 - - - . . . . . . . . | . . 3 . 4 . 5 . 7 - 5 - 4 . 3 . | 1 - - - - - - - . . . . . . . ."],
        "chorus_tune": ["5 - - . 4 . 5 . 7 - - - 5 . 4 . | 3 - - . 1 . 3 . 4 - - - . . . . | 5 - - . 4 . 5 . 1' - - - 7 . 5 . | 4 - - - 3 - - - . . . . . . . .",
                        "5 - - . 4 . 5 . 7 - - - 5 . 4 . | 3 - - . 1 . 3 . 4 - - - . . 5 4 | 3 - - . 1 . 7, . 1 - - - . . . . | 1 - - - - - - - . . . . . . . ."],
        "answer": ". . . . . . . . . . 5 . 4 . 3 .", "high": ". . 5 . 1' . . . . . 5 . 7 . . .",
        "leads": {"A": FL, "B": EP}, "lead_names": {"A": "flute", "B": "electric piano"}, "answers": {"A": EP, "B": FL}},
    # 2. Color Your Night's keys and groove with Pull the Trigger's horn section and spiccato strings, G minor
    "afterglow_avenue": {
        "title": "Afterglow Avenue", "inspired": "Color Your Night + Pull the Trigger (Persona 5 / Royal)", "bpm": 98.0,
        "tonic": 7, "bass_lo": 31, "piano_lo": 50, "lead_base": 67, "hook_base": 62, "hook_name": "organ",
        "verse": ["Gm9|Bb6", "Ebmaj7|D7", "Cm9|F7", "Bbmaj7|D7"],
        "chorus": ["Ebmaj7|D7", "Gm7|F7", "Cm9|Bb6", "Am7b5|D7"],
        "hook": "5 . . 5 . . 7 . 1' . . . 7 . 5 . | 4 . . 4 . . 5 . 3 - - - . . . . | 5 . . 5 . . 7 . 1' . . . 3' . 2' . | 1' - - - 7 - 5 - . . . . . . . .",
        "hook_inst": ORG, "horns": True, "horn_trumpet": False, "strings_riff": True,  # trumpets didn't suit it
        "verse_tune": [". . 5 . 5 . 4 . 3 - - . 1 . 3 . | 4 - - - 3 - - - . . . . . . . . | . . 5 . 5 . 4 . 3 - - . 5 . 7 . | 1' - - - 7 - - - . . . . . . . .",
                       ". . 5 . 5 . 4 . 3 - - . 1 . 3 . | 4 - 5 - 4 - 3 - . . . . . . . . | . . 3 . 3 . 2 . 1 - - . 7, . 1 . | 2 - - - 1 - - - . . . . . . . ."],
        "chorus_tune": ["1' - - . 7 . 5 . 7 - - . 1' . 2' . | 3' - - - 2' - 1' - . . . . . . . . | 1' - - . 7 . 5 . 4 - - . 5 . 7 . | 5 - - - - - - - . . . . . . . .",
                        "1' - - . 7 . 5 . 7 - - . 1' . 2' . | 3' - - - 2' - 1' - . . . . . . . . | 1' - - . 7 . 5 . 4 - - . 3 . 2 . | 1 - - - - - - - . . . . . . . ."],
        "answer": ". . . . . . . . . . 3 . 4 . 5 .", "high": ". . 7 . 5' . . . . . 7 . 5' . . .",
        "leads": {"A": EP, "B": FL}, "lead_names": {"A": "electric piano", "B": "flute"}, "answers": {"A": "sfz:tenor_sax", "B": EP}},
    # 3. the piano's song: the acoustic piano carries the melody, the organ holds the hook, C minor and a little slower
    "velvet_static": {
        "title": "Velvet Static", "inspired": "Color Your Night (Persona 5 Royal)", "bpm": 92.0, "tonic": 0, "bass_lo": 28,
        "piano_lo": 45, "lead_base": 72, "hook_base": 60, "hook_name": "organ",
        "verse": ["Cm9|Eb6", "Abmaj7|G7sus4", "Fm9|Bb7", "Ebmaj7|G7"],
        "chorus": ["Abmaj7|Gm7", "Fm9|Bb7", "Ebmaj7|Cm9", "Dm7b5|G7"],
        "hook": "3 - 2 - 1 - 7, - 1 - - - 5 - - - | 4 - 3 - 2 - 1 - 2 - - - . . . . | 3 - 2 - 1 - 7, - 1 - 3 - 5 - 1' - | 7 - - - 6 - - - 5 - - - . . . .",
        "hook_inst": ORG,
        "verse_tune": [". . 5 . 6 . 5 . 3 - - - 2 . 1 . | 2 - - - . . . . . . . . . . . . | . . 5 . 6 . 5 . 1' - - - 7 . 6 . | 5 - - - . . . . . . . . . . . .",
                       ". . 5 . 6 . 5 . 3 - - - 2 . 1 . | 2 - 3 - 4 - 3 - . . . . . . . . | . . 1 . 2 . 3 . 4 - - - 3 . 2 . | 1 - - - - - - - . . . . . . . ."],
        "chorus_tune": ["6 - - . 5 . 6 . 1' - - - 7 . 6 . | 5 - - - 3 - - - . . . . . . . . | 6 - - . 5 . 6 . 1' - - - 2' . 3' . | 2' - - - 1' - - - . . . . . . . .",
                        "6 - - . 5 . 6 . 1' - - - 7 . 6 . | 5 - - - 3 - - - . . . . . . . . | 4 - - . 3 . 2 . 3 - - - 2 . 7, . | 1 - - - - - - - . . . . . . . ."],
        "answer": ". . . . . . . . . . 1' . 7 . 5 .", "high": ". . 5 . 1' . . . . . 3' . 1' . . .",
        "leads": {"A": PNO, "B": FL}, "lead_names": {"A": "piano", "B": "flute"}, "answers": {"A": FL, "B": EP}},
}
