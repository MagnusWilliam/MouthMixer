"""Jazz-funk band songs built from the Pull the Trigger dissection (listening/pull-the-trigger, PERSONA_PRODUCTION 13).

Measured: 146 BPM, straight 8ths (the first profile's "97.5 shuffle" was the tracker hearing the 8ths as triplets),
the band ~10 ms ahead of the beat. The sequence: a horn-and-string hook with no vocal; verses with NO horns (vocal,
drums, busy bass, quiet piano, a quiet string riff, a faint guitar); choruses where back vocals come in, the piano and
strings come up ~7 dB, the horn section answers with stabs that land with the kick's accents and the guitar comes up
~6 dB; a keyboard solo with the vocal out; a bridge that wanders chromatically (vocal with horns and strings); the last
choruses; out. Instruments as the shoot-out found: tenor sax (the sax section, within 1.9 dB of its overtones), the Iowa
fortissimo trumpet on top, spiccato violins for the string riff (within 1.3 dB), the acoustic piano, a clean guitar.
Takes: two leads where the singer is, each with a suggested-vocal version (a guide voice; in the choruses a quieter
harmony a third under it, as the reference's back vocals).
"""

from __future__ import annotations

import numpy as np

from . import refkit as K
from .refsongs import T

FORM = [("Intro", "intro", 8, 3), ("Verse 1", "verse", 16, 2), ("Chorus 1", "chorus", 16, 3), ("Verse 2", "verse", 16, 2),
        ("Chorus 2", "chorus", 16, 3), ("Keys solo", "solo", 8, 2), ("Bridge", "bridge", 16, 2), ("Chorus 3", "chorus", 16, 3),
        ("Outro", "outro", 8, 2)]
# the measured groove (16 steps): kick 1, the 16th before the "and" of 1, the "and"s of 2, 3, 4; snare 2 and 4 with
# ghosts ~16 dB down around 3 and before the bar; hats on 8ths accented on 1, the "and" of 2 and 4; a ride wash
GROOVE = {"kick": "x.hx..x...x...x.", "snare": ["....x..h.h..x...", "....x..h.h..x..h"], "hat": "X.x.x.X.X.x.X.x.",
          "ride": "x.x.x.x.x.x.x.x."}
PUSH = 0.024  # the band sits ~10 ms ahead of the beat (0.024 beats at 146)


def _in(plan, n, kinds) -> bool:
    return plan.sec_at(int(n[0] // 4)).kind in kinds


def _third_below(plan, p: int) -> int:
    pcs = set(plan.scale_pc())
    q, steps = p - 1, 0
    while True:
        if q % 12 in pcs:
            steps += 1
            if steps == 2:
                return q
        q -= 1


def build(r: dict, variant: str = "A", seed: int = 5):
    rng = np.random.default_rng(seed)
    vocal, take = variant.endswith("V"), variant[0]
    progs = {"intro": r["verse"], "verse": r["verse"], "chorus": r["chorus"], "solo": r["verse"], "bridge": r["bridge"],
             "outro": r["verse"]}
    plan = K.Plan(r["bpm"], r["tonic"], "minor", FORM, progs)  # straight 8ths and 16ths
    kit = {2: GROOVE, 3: GROOVE}
    drums = K.drums(plan, kit, rng, fills="toms")
    hats = {K.DRUM["hat"], K.DRUM["open"], K.DRUM["pedal"]}  # kit:cyn reads velocity as dB: hats to their level
    drums = [(max(0.0, s - (PUSH if k != K.DRUM["kick"] else PUSH / 2)), l, k, min(127, v + 22) if k in hats else v)
             for s, l, k, v in drums]
    busy = ["R..R.ROR.RO.R.R.", "R.OR.RR.R..OR.RA", "R..R.R5R.RO.R.OA"]
    bass, _ = K.bass(plan, {2: busy, 3: busy}, lo=r["bass_lo"], legato=0.6, rng=rng)
    piano = K.comp(plan, {"intro": "x-------x-------", "verse": "x-------x-------", "chorus": ["x--x--x---x--x--", "X--x--x-x-x--x--"],
                          "bridge": "x-------x-------", "solo": "x-------x-------", "outro": "x-------x-------"},
                   lo=r["piano_lo"], hi=r["piano_lo"] + 18, size=4, vel=72, rng=rng)  # crisp: no ringing into the next chord
    piano_quiet = [(s, l, p, v - 10) if _in(plan, (s,), ("verse", "bridge")) else (s, l, p, v) for s, l, p, v in piano]

    def tune(texts, kinds, base, vel):
        return K.fit([n for s in plan.secs if s.kind in kinds for k, bar in enumerate(range(0, s.bars, 4))
                      for n in K.melody(plan, s.start + bar, texts[k % len(texts)], base=base, grid=0.25, vel=vel)], plan)

    lead = K.humanise(K.flourish(K.lengthen(tune(r["verse_tune"], ("verse",), r["lead_base"], 96) +
                                            tune(r["chorus_tune"], ("chorus",), r["lead_base"], 102) +
                                            tune(r["bridge_tune"], ("bridge",), r["lead_base"], 96), max_gap=0.3, overlap=0.02),
                                 plan, rng), rng, 4)
    hook = K.humanise(tune([r["hook"]], ("intro", "outro"), r["hook_base"], 104), rng, 3)
    hook_sax = [(s, l, p - 12, v - 6) for s, l, p, v in hook]  # the sax section an octave under the trumpet
    solo = K.humanise(K.flourish(K.lengthen(tune([r["hook"]], ("solo",), r["hook_base"] + 12, 108), max_gap=0.8, overlap=0.03),
                                 plan, rng), rng, 4)
    # horn stabs with the kick's accents (1, the "and" of 2, the "and" of 4) in the choruses and under the bridge melody
    stabs = K.comp(plan, {"chorus": ["s.....s.......s.", "s.....s...s...s."], "bridge": "s.......s......."},
                   lo=58, hi=72, size=3, vel=100, short=0.32, rng=rng)
    top = [(s, l, p + 12, v) for s, l, p, v in stabs if p == max(q for t, _, q, _ in stabs if abs(t - s) < 0.05)]
    # the second half does more (the user: from ~2:15 "the horns could be doing a bit more"): held horn chords that
    # swell under the bridge melody, busier stabs in the last chorus, and a short horn fill closing each 4-bar phrase
    late = [s_ for s_ in plan.secs if s_.name in ("Bridge", "Chorus 3")]
    horn_pads = [(s, 3.5, p, 70) for s, l, p, v in K.pad(plan, (2,), lo=55, hi=70, size=3, vel=70) if _in(plan, (s,), ("bridge",))]
    stabs3 = K.comp(plan, {"chorus": "s..s..s...s...s."}, lo=58, hi=72, size=3, vel=104, short=0.3, rng=rng)
    stabs = [n for n in stabs if not plan.sec_at(int(n[0] // 4)).name == "Chorus 3"] +             [n for n in stabs3 if plan.sec_at(int(n[0] // 4)).name == "Chorus 3"]
    fills = [n for s_ in late for bar in range(3, s_.bars, 4)
             for n in K.melody(plan, s_.start + bar, ". . . . . . . . 5 6 7 1' 2' - 1' .", base=r["hook_base"], grid=0.25, vel=100)]
    top = [(s, l, p + 12, v) for s, l, p, v in stabs if p == max(q for t, _, q, _ in stabs if abs(t - s) < 0.05)]
    # the spiccato string riff all through (16ths before 2 and 4 accented), up ~7 dB in the choruses and the intro
    riff = K.comp(plan, {"intro": "x..x...x..xx.x..", "verse": "x..x...x..xx.x..", "chorus": "x..x..xx.x.x.x.x",
                         "bridge": "x..x...x..xx.x..", "solo": "x..x...x..xx.x..", "outro": "x..x...x..xx.x.."},
                  lo=55, hi=76, size=2, vel=92, short=0.14, rng=rng)
    riff = [(s, l, p, v - 12) if not _in(plan, (s,), ("chorus", "intro")) else (s, l, p, v) for s, l, p, v in riff]
    gtr = K.comp(plan, {"verse": "..x...x...x...x.", "chorus": "..x.x.x...x.x.x.", "bridge": "..x...x...x...x.",
                        "solo": "..x...x...x...x.", "outro": "..x...x...x...x."}, lo=57, hi=70, size=4, vel=84, short=0.14, rng=rng)
    gtr = [(s, l, p, v + 8) if _in(plan, (s,), ("chorus",)) else (s, l, p, v) for s, l, p, v in gtr]
    epiano_solo = [(s, l, p, v - 18) for s, l, p, v in solo]  # the digital piano doubles the solo, layered
    lead_inst = "legato:" + r["leads"][take]  # notes that touch slur (very close notes "clipped awkwardly")
    shift = r.get("lead_octave", {}).get(take, 0) * 12  # each lead in its own register (a tenor sax an octave down)
    lead_played = [(s, l, p + shift, v) for s, l, p, v in lead]
    # the accompaniment makes room for whatever carries the tune in this take (the lead as played, or the voice)
    tune_now = [(s, l, p - 12, v) for s, l, p, v in lead] if vocal else lead_played
    piano_quiet, riff, gtr = (K.make_room(x, tune_now) for x in (piano_quiet, riff, gtr))
    # kit:ptt: matched to Pull the Trigger's live kit (DrumSep shoot-out: Unruly kick, Unruly 14" rimshot, MuldjordKit hat)
    tracks = [T("Drums", "drums", "kit:ptt", drums), T("Bass", "bass", "sfz:bass_finger@ptt", bass),
              T("Piano", "comp", "sfz:piano@cyn", piano_quiet, pan=-0.15),
              T("Keys solo: piano", "counter", "sfz:piano@cyn", solo, pan=-0.05),
              T("Keys solo: electric piano", "counter", "synth:epiano_cyn", epiano_solo, pan=0.1),
              T("Hook: trumpet", "counter", "sfz:trumpet_ff@ptt", hook, pan=0.15),
              T("Hook: sax section", "counter", "sfz:tenor_sax@ptt", hook_sax, pan=-0.2),
              T("Horns: sax", "counter", "sfz:tenor_sax@ptt", stabs, pan=-0.3), T("Horns: trumpet", "counter", "sfz:trumpet_ff@ptt", top, pan=0.3),
              T("Horns: pads", "pad", "legato:sfz:tenor_sax", horn_pads, pan=-0.15),
              T("Horns: fills", "counter", "legato:sfz:trumpet_ff", K.fit(fills, plan), pan=0.2),
              T("Strings (spiccato riff)", "comp", "sfz:violins_spic@ptt", riff, pan=0.25),
              # the riff's low strings (Pull the Trigger's strings reach down to B-flat 2: cellos, under the violins)
              T("Strings: cellos", "comp", "sfz:cellos_spic@ptt", [(s, l, p - 12, v - 4) for s, l, p, v in riff if p - 12 >= 36], pan=-0.1),
              T("Guitar", "comp", "gtrm:sfz:hollow_dry", gtr, pan=0.4)]
    if vocal:
        guide = [(s, l, p - 12, v) for s, l, p, v in lead]
        harmony = [(s, l, _third_below(plan, p - 12), v - 10) for s, l, p, v in lead if _in(plan, (s,), ("chorus",))]
        tracks += [T("Suggested vocal (guide)", "lead", "synth:vocal_guide", guide),
                   T("Backing vocal (guide)", "counter", "synth:vocal_guide", harmony, pan=-0.25),
                   T("Lead under the vocal", "counter", lead_inst, lead_played, pan=0.05)]
    else:
        tracks.append(T("Lead: " + r["lead_names"][take], "lead", lead_inst, lead_played))
    # a proper intro: the horn hook and the string riff alone for two bars, then the band
    for t in tracks:
        if t.role in ("drums", "bass") or t.name in ("Piano", "Guitar"):
            t.notes = [n for n in t.notes if n[0] >= 8]
    cats = {"Drums": "drums", "Bass": "bass", "Piano": "piano", "Keys solo: piano": "piano", "Guitar": "guitar",
            "Suggested vocal (guide)": "lead"}
    cats.update({t.name: "lead" for t in tracks if t.name.startswith("Lead: ")})
    gains = {"Keys solo: piano": 4, "Keys solo: electric piano": -6, "Hook: sax section": -3, "Horns: sax": -4,
             "Horns: trumpet": -6, "Horns: pads": -9, "Horns: fills": -5, "Strings (spiccato riff)": -4, "Strings: cellos": -7, "Backing vocal (guide)": -8, "Lead under the vocal": -7}
    return plan, tracks, gains, cats


RECIPES = {
    "safety_off": {
        "title": "Safety Off", "inspired": "Pull the Trigger (Persona 5)", "bpm": 146.0, "tonic": 7, "bass_lo": 31,
        "piano_lo": 50, "lead_base": 62, "hook_base": 62,
        "verse": ["Gm9|Gm7", "Cm9|Cm7", "Ebmaj7|Ebmaj9", "D7sus4|D7"],
        "chorus": ["Ebmaj7|F9", "Dm7|Gm7", "Cm9|F7", "Bbmaj7|D7"],
        "bridge": ["Abmaj7|G7sus4", "Gm7|Gbmaj7", "Fm7|Bb7", "Ebmaj7|D7"],
        "hook": "1' . 7 . 5 . . 4 . . 5 . 7 . . . | 1' . 7 . 5 . . 4 . 3 . 1 - - - | 1' . 7 . 5 . . 4 . . 5 . 7 . 2' . | 1' - - - . . 7 . 1' - - - . . . .",
        "verse_tune": [". . 1 . 1 . 3 . 4 . 3 . 1 . . . | . . 1 . 1 . 3 . 5 . 4 . 3 - - - | . . 1 . 1 . 3 . 4 . 3 . 1 . 7, . | 1 - - - . . . . . . . . . . . .",
                       ". . 5 . 5 . 4 . 3 . 4 . 5 . . . | . . 5 . 5 . 4 . 3 . 1 . 3 - - - | . . 4 . 4 . 3 . 2 . 1 . 7, . 1 . | 1 - - - . . . . . . . . . . . ."],
        "chorus_tune": ["5 - - - 4 - 5 - 7 - - - 5 - - - | 4 - 3 - 4 - 5 - 3 - - - . . . . | 5 - - - 4 - 5 - 1' - - - 7 - 5 - | 4 - - - 3 - - - #7, - - - . . . .",
                        "5 - - - 4 - 5 - 7 - - - 5 - - - | 4 - 3 - 4 - 5 - 3 - - - . . 5 . | 1' - - - 7 - 5 - 4 - 3 - 2 - 1 - | 1 - - - - - - - . . . . . . . ."],
        "bridge_tune": ["3 - - - b2 - - - 1 - - - 7, - - - | 1 - - - 2 - - - 3 - - - . . . . | 4 - - - 3 - - - 2 - - - 1 - - - | 2 - - - - - - - #7, - - - . . . ."],
        "leads": {"A": "sfz:tenor_sax@ptt", "B": "sfz:trumpet_ff@ptt"}, "lead_names": {"A": "tenor sax", "B": "trumpet"},
        "lead_octave": {"A": -1, "B": 0}},
}
