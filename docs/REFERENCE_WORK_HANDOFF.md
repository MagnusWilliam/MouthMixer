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
- **`tools/quick_dissect.py <slug> "<title>"`**: first_look.html (tempo, groove, census, where parts play), saves the
  tracked beats in quick.json; when the snare hits every beat it writes `tempo_check_<bpm>.ogg` clicks at x1 and x2
  (the user picks by ear). **`tools/first_proofs.py <slug> "<title>"`**: round-1 original-vs-mine for any dissected
  song (drums on the closest kit, bass, up to four melodic parts; one-sound stems grouped; overtone doubles dropped
  for one-voice parts; brass section fallback; tone per window) -> `listening/<slug>/round1/` + proofs.html.
- Self-check before handing over songs: the take checker (scratchpad `check_takes.py`, worth moving into tools/):
  per-section who-plays grid, intro contents, lead blips/overlaps, clipping, sudden jumps, endings.

## Instruments that measured right (shoot-outs)
- Color Your Night: kit `kit:cyn` (velocity = dB, refkit hats need +22), `sfz:bass_finger@cyn_heavy`, `sfz:piano@cyn`
  (back part), `synth:epiano_cyn` (FM e-piano: h2 -8, h3 -18.5 dB), `synth:organ_cyn@cyn` (Leslie 4.7 Hz, 45 ms swell),
  `sfz:flute` (the verse "violin" is a flute; `sfz:flute_nv` under C4), `sfz:hollow_dry` guitar (+12 cents in CYN).
- Pull the Trigger: `sfz:tenor_sax` (sax section), `sfz:trumpet_ff` (Iowa fortissimo, the only bright enough trumpet),
  `sfz:violins_spic` (spiccato riff), `kit:ptt` (Unruly kick + 14in rim, Muldjord hat).
- Instrument facts (audit 2026-10-18): `bass_stac` needs `key_shift` 12 like the other bass maps (it played an octave
  low, B0-A#1 silent); basses end at E4, `guitar_clean` at D6. `test_sampler` guards this.

## Status of each piece (2026-10-18, after the overnight batch)
- **Color Your Night proofs**: rounds 1-18 in `listening/color-your-night/` + `report.html` (newest round on top).
  Bass/drums/organ accepted. Guitar still the weak spot (separation-limited; one guitar, +12 cents; pattern version as
  an alternative). Piano: three layers (acoustic back, FM e-piano melody, a quiet high acoustic layer); round 18 made
  the back part simple held chords per the user. Flute good; low notes fixed in r18.
- **Pull the Trigger**: dissected (`listening/pull-the-trigger/report.html`): **146 BPM straight, not 97.5 shuffle**.
  Part-by-part proofs in `round1/` and `round2/` (fitted tones in `assets/tone/ptt.json`, cello line added). Weak spot:
  the loudness shape in the intro (bass, sax, trumpet).
- **Burn My Dread, It's Going Down Now**: first looks + round-1 proofs (`listening/<slug>/round1/proofs.html`).
  Tempo is ambiguous for both (97/194; 84/168: snare on every beat): the user picks by ear (REVIEW items 28-31).
  Burn My Dread: the 53-stem "strings"/"guitar"/"electric-guitar" are ONE driven guitar (0.90-0.95 alike; strings
  can't reach its notes); its bass changes sound between sections (bright, then dark). It's Going Down Now: a brass
  section plus a high voice above any trumpet in the intro (flute stand-in; ask the user what it is).
- **Overnight queue (2026-10-18 01:08 on)**: all 31 references in `refrence audio/persona/` dissected one at a time in
  priority order (scratchpad `queue.sh` / `queue.txt`, logs in `qlogs/`), each followed by first_proofs
  (`proofs_watch.sh`), REVIEW.html section E rebuilt as each lands. Order: Full Moon Full Life (done: 96 or 192 BPM),
  Mass Destruction, Take Over, Beneath the Mask, Life Will Change, School Days, Signs of Love, Wake Up Get Up Get Out
  There, Rivers in the Desert, Aria of the Soul, A Way of Life, When the Moon's..., Price, Want to Be Close, Time to
  Make History, Reach Out to the Truth, Heartbeat Heartbreak, Tokyo Daylight, Iwatodai Dorm, Butterfly Kiss, Layer
  Cake, Your Affection, Desire, Blooming Villain, Master of Shadow, I'll Face Myself, After the Battle, Have a Short
  Rest, three Tartarus tracks. ~45 min each: check `analysis/<slug>/quick.json` for what finished.
- **Songs in the app**: Paint the City `make-20261017-232325-355f`, Neon Undertow `...233059-d87a`, Afterglow Avenue
  `...233922-e9fa`, Velvet Static `...234915-d87f` (listening/night-city/), Safety Off `make-20261018-011145-39da`
  (kit:ptt, ptt tones, cellos, bridge horns, and the flourish fix: its lead's phrase-end runs were 51 ms blips at 146
  BPM, the clipping the user heard). Self-checked: intros = hook (+ soft piano / strings) only for 2 bars, no clipping,
  no jumps, faded ends, guide voice raps in verse 1 + breakdown. Older builds still in the app, toss once the user has
  compared: `...195854-758a`, `...200502-d123`, `...201039-740a`, `...201658-a429`, `...211454-aa85`, `...235906-b422`.
- **Review page**: `listening/REVIEW.html`, 43 numbered items + the overnight references list (section E).

## The user's latest notes (to act on)
- All Night City songs: **proper intros** (melody first, band after). Afterglow Avenue: trumpets don't suit it; the
  sudden start throws them off. Neon Undertow: the guitar needs fine-tuning; the rest is good.
- Safety Off: **A is the favourite** (melody catchy); trumpets clip awkwardly on very close notes mid-verse (slur
  them); the second half (~2:15) needs the horns doing more; **the drum kit should be different** (match a live kit).
- Next references (user approved the order): Burn My Dread, It's Going Down Now, Full Moon Full Life; then School Days,
  Signs of Love, A Way of Life, When the Moon's Reaching Out Stars. The user will add more (suggested list given:
  Last Surprise, Beneath the Mask, Mass Destruction -Reload-, Price, Aria of the Soul, and others).
- Overnight batch: ~20-30 short items + a morning review page with keep/drop/note per item.
