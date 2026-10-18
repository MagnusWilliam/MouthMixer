# Reference work handoff (Persona dissection + songs), 2026-10-17

Everything a fresh session needs to carry on the reference-song work without the old conversation. Read this first,
then `docs/PERSONA_PRODUCTION.md` sections 11-15 (the measured lessons).

## The user and how they work
- Solo dev; wants Persona-style music for their game (LINE ZERO) and their own catchy, original songs. Listens to every
  proof and gives precise ear notes; their ear has been right every time (flute not violin, two keyboards, a third
  keyboard layer, guitar sounding like a piano, guitar out of tune).
- **Rules:** "don't take shortcuts"; never lump tagged layers into the wrong part; measure their complaint before
  changing anything; switch off changes that don't measurably help; tell them honestly when a metric gets worse.
  Free downloads OK, **up to 5 GB** (licence-checked, logged in `docs/INSTRUMENTS.md`). Never commit the reference FLACs
  (`refrence audio/persona/`, gitignored) or `listening/` (gitignored). Commit to main locally; push only when asked.
- **Feedback loop the user proposed (2026-10-17):** many short attempts (hook sketches), they give quick keep/drop
  notes, I learn their taste. ~20-30 short items per batch, then wait for feedback.
- **Standing wishes:** every song gets an **instrumental and a suggested-vocal take** (guide voice; rap guide where the
  reference raps); **proper intros** (melody/hook first, the band entering after a bar or two, as Color Your Night does;
  never "all in" from bar 1); instruments must complement each other; melodies catchy, with **flair** at phrase ends;
  the song must follow its reference's **sequence** (e.g. Color Your Night's two rap sections).
- **Melody philosophy (user, 2026-10-17):** a signature instrument (Color Your Night: the **organ**) states the melody
  up front and sets it; the voice takes it over later. Use that idea (not every song needs the organ).

## Tools (all local)
- Separation: Demucs `htdemucs_6s`; BS-RoFormer SW 6 stems + MDX23C DrumSep (`~/MouthMixer/models/separator`, via
  `audio-separator`); MVSep Mega 53 stems (`~/MouthMixer/tools/MSST`, `models/msst`).
- Transcription: Basic Pitch (ONNX); ByteDance piano (pedal); pYIN contours (`reference/voiceline.py`); **YourMT3+**
  (`tools/ymt3/`, labels each note's instrument; transformers must stay 4.40.2); **Klangio** strumming
  (`tools/klangio/`, strum direction; weak on electric funk guitar).
- **`tools/dissect.sh <flac> <slug>`** runs every separation + the YourMT3+ census in one go (~30-40 min CPU) into
  `~/MouthMixer/analysis/<slug>/`. Windows Python needs `C:/` paths (cygpath -m); never `/c/`.
- Analysis helpers: `reference/notefix.py` (merge/hold/retune/in_key/gate/strum/skyline/clean_back/ringing),
  `reference/chordchart.py` (chart, `sounding`), `arrange/tone.py` (fit tone curves), `arrange/slicer.py`
  (scale slicing, `trim_note`), `instruments.measure_tuning` (+ `assets/tuning/`).
- Playing models: `arrange/guitar.py` (`shape`, `widen`, `upstroke`), instrument modes `gtr:` / `gtrm:` (strummed
  guitar, wide / mono), `legato:` (slurs touching notes), `arrange/legato.py`.
- Song builders: `studio/nightcity.py` (Color Your Night family: sequence with rap sections, flair, takes A/AV/B/BV),
  `studio/trigger.py` (Pull the Trigger family, 146 BPM band). `refkit.flourish`, `refkit.rap_flow`,
  `refkit.make_room` (drop chord notes a half step from a held melody note), `refkit.register` (compound keys).
- Critic notes: melody judged in the first section the lead plays; "buried" measured where the lead plays.

## Instruments that measured right (shoot-outs)
- Color Your Night: kit `kit:cyn` (velocity = dB, refkit hats need +22), `sfz:bass_finger@cyn_heavy`, `sfz:piano@cyn`
  (back part), `synth:epiano_cyn` (FM e-piano: h2 -8, h3 -18.5 dB), `synth:organ_cyn@cyn` (Leslie 4.7 Hz, 45 ms swell),
  `sfz:flute` (the verse "violin" is a flute; `sfz:flute_nv` under C4), `sfz:hollow_dry` guitar (+12 cents in CYN).
- Pull the Trigger: `sfz:tenor_sax` (sax section), `sfz:trumpet_ff` (Iowa fortissimo, the only bright enough trumpet),
  `sfz:violins_spic` (spiccato riff). Its drum kit is NOT matched yet (live kit): do a DrumSep shoot-out.

## Status of each piece (2026-10-18, after the overnight batch)
- **Color Your Night proofs**: rounds 1-18 in `listening/color-your-night/` + `report.html` (newest round on top).
  Bass/drums/organ accepted. Guitar still the weak spot (separation-limited; one guitar, +12 cents; pattern version as
  an alternative). Piano: three layers (acoustic back, FM e-piano melody, a quiet high acoustic layer); round 18 made
  the back part simple held chords per the user. Flute good; low notes fixed in r18.
- **Pull the Trigger**: dissected (`listening/pull-the-trigger/report.html`): **146 BPM straight, not 97.5 shuffle**.
  Part-by-part proofs in `round1/` and `round2/` (fitted tones in `assets/tone/ptt.json`, cello line added). Weak spot:
  the loudness shape in the intro (bass, sax, trumpet).
- **Burn My Dread, It's Going Down Now**: run through `tools/dissect.sh` + `tools/quick_dissect.py` (first_look.html each).
  Both have a snare as loud on every beat as on 2 and 4, so the tempo is ambiguous (97.5 or 195; 84 or 168): the user
  picks by ear from the `tempo_check_*.ogg` clicks (REVIEW items 28-31). Build the comparisons on the chosen grid.
- **quick_dissect tempo logic**: candidates folded into 72-160 BPM, refined on the snare's two-beat cycle, then the
  bar grid follows *tracked beats* (a fixed grid smeared Burn My Dread); the crispest kick/snare bar wins.
- **Songs in the app** (overnight re-render 2026-10-17 23:23-00:25, intros + fixes from the user's notes, all takes
  0.84-0.94): Paint the City `make-20261017-232325-355f`, Neon Undertow `...233059-d87a`, Afterglow Avenue
  `...233922-e9fa`, Velvet Static `...234915-d87f` (listening/night-city/), Safety Off `...235906-b422` (kit:ptt,
  ptt tones, cellos, bridge horns; listening/safety-off/). The previous builds (`...195854-758a`, `...200502-d123`,
  `...201039-740a`, `...201658-a429`, `...211454-aa85`) are still in the app: toss them once the user has compared.
- **Review page**: `listening/REVIEW.html`, 31 items (songs, 16 hook sketches, Pull the Trigger proofs, Color Your Night
  round 18, the two tempo questions).

## The user's latest notes (to act on)
- All Night City songs: **proper intros** (melody first, band after). Afterglow Avenue: trumpets don't suit it; the
  sudden start throws them off. Neon Undertow: the guitar needs fine-tuning; the rest is good.
- Safety Off: **A is the favourite** (melody catchy); trumpets clip awkwardly on very close notes mid-verse (slur
  them); the second half (~2:15) needs the horns doing more; **the drum kit should be different** (match a live kit).
- Next references (user approved the order): Burn My Dread, It's Going Down Now, Full Moon Full Life; then School Days,
  Signs of Love, A Way of Life, When the Moon's Reaching Out Stars. The user will add more (suggested list given:
  Last Surprise, Beneath the Mask, Mass Destruction -Reload-, Price, Aria of the Soul, and others).
- Overnight batch: ~20-30 short items + a morning review page with keep/drop/note per item.
