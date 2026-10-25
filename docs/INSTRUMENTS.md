# Instruments: free sampled libraries, synths and the SFZ player (2026-10-15)

The General MIDI soundfont (GeneralUser GS) can't sound like the Persona band. Free sample libraries whose
licences allow released music now replace it for the parts that matter, played by `arrange/sampler.py` (an
SFZ player in numpy) and registered in `arrange/instruments.py`. They live in `<library>/instruments/`
(`%USERPROFILE%\MouthMixer\instruments`), are never committed, and every instrument falls back to its GM
cousin when its library isn't installed, so songs still render everywhere.

| Key | Library | Author | Licence | Notes |
|---|---|---|---|---|
| `sfz:rhodes` | jRhodes3d (stereo, no crossfades) | Jeff Learman | samples CC-BY-SA; music made with it free to use | 1977 Rhodes Mark I; our auto-pan, chorus, light amp, -4 dB at 300 Hz |
| `sfz:bass_finger`, `sfz:bass_ghost`, `sfz:bass_stac` | Black And Blue Basses (the black Washburn, fingers, neck pickup) | Karoryfer Samples | CC0 | mapped an octave above how it sounds: played with a +12 key shift; p/mp/mf/f layers, 4 round robins |
| `kit:muldjord` | MuldjordKit | DrumGizmo team (FreePats) | **CC-BY 4.0: credit** | GM drum notes mapped onto its keys 48-66; closed hat chokes the open hat |
| `kit:latin` | VCSL congas, bongos, tambourine, triangles, shaker | Versilian Studios | CC0 | on GM percussion notes (60-65, 54, 80-82) |
| `sfz:ukulele` (+ `gtr:sfz:ukulele` strummed) | FreePats Ukulele 2026-08-11 (tenor, 13 notes + body tap) | Mateusz Dąbrowski (FreePats) | CC0 | added 2026-10-25 for the cozy set; the `chuck` sample would not unpack (7-Zip delta filter) and is left out |
| `sfz:accordion` | FreePats Button Accordion HN 2024-03-29 (Hohner) | Jeff Stauffer, michael02022 (FreePats) | CC0 | added 2026-10-25 |
| `sfz:clarinet` | FreePats Clarinet 2019-08-18 | Tyler and Kaili Dence (FreePats) | CC0 | added 2026-10-25 |
| `sfz:recorder` | FreePats Recorder 2020-12-05 (wooden) | Eugene Vlaskin (FreePats) | CC0 | added 2026-10-25 |
| `sfz:acoustic_guitar` (+ `gtr:`) | FreePats FSS Steel-String Guitar small 2020-05-21 | Gary Campion / FlameStudios (FreePats) | GPL-3+ with the FreePats special exception: music made with it is not covered by the GPL | added 2026-10-25 |
| `sfz:marimba`, `xylophone`, `xylophone_hard`, `glockenspiel`, `vibraphone`, `kalimba`, `hand_chimes`, `ocarina`, `soprano_recorder`, `harmonica`, `folk_harp` | VCSL (full library) | Versilian Studios | CC0 | added 2026-10-25; SFZ from the file names (`folder_sfz`); VCSL names middle C "C3" like VSCO (measured: every one played an octave high before the fix) |
| `kit:cozy` | MuldjordKit + VCSL claps, woodblock, slit drum, claves, shakers, sleigh bells, cowbell | as above | CC-BY 4.0 (Muldjord) + CC0 | added 2026-10-25; GM notes 39, 54, 56, 69, 70, 75-77, 81-83 |
| `sfz:piano` | Salamander Grand Piano V3 (FLAC) | Alexander Holm | **CC-BY 3.0: credit** | |
| `sfz:violins`, `violins_spic`, `violins_pizz`, `violas`, `cellos`, `cellos_spic` | VSCO-2 Community Edition | Versilian Studios | CC0 | SFZ generated from the file names (`folder_sfz`) |
| `sfz:violin_solo` | University of Iowa Musical Instrument Samples, Violin (2012) arco stereo, pp/mf/ff | University of Iowa Electronic Music Studios | "freely available... may be downloaded and used for any projects" (no formal licence file) | added 2026-10-17; sliced from chromatic scales by `arrange/slicer.py`, each note tuned onto its pitch, 17 mistuned or wrong-note slices dropped; the highest string that can play a note is used (first-position sound) |
| `sfz:flute`, `flute_nv`, `flute_exp` | VSCO-2 Community Edition, Woodwinds/Flute (sustain with vibrato, non-vibrato, expressive) | Versilian Studios | CC0 | added 2026-10-17 (~116 MB); Color Your Night's verse line, heard by YourMT3+ as flute-family; lowest note C4 (MIDI 60) |
| `sfz:trumpet_ff` | University of Iowa MIS (2014 pitch files), B-flat trumpet, fortissimo with vibrato | University of Iowa Electronic Music Studios | "freely available... for any projects" (no formal licence file) | added 2026-10-17 (22 MB, 35 notes E3-D6), trimmed and tuned by `slicer.trim_note`; much brighter than VSCO's (Pull the Trigger's trumpet) |
| `sfz:trumpet`, `trumpet_stac`, `trombone`, `trombone_stac`, `horn` | VSCO-2 CE brass | Versilian Studios | CC0 | |
| `sfz:tenor_sax` | FreePats Tenor Saxophone | FreePats | CC0 | |
| `sfz:guitar_clean` | FreePats FSBS Clean Electric (bridge) | FreePats | CC0 | our amp: drive, +3 dB at 2.4 kHz |
| `synth:organ_jazz/gospel/rock/soft` | our tonewheel organ (`arrange/synths.py`) | | ours | drawbars, click, 3rd-harmonic percussion, chorus-vibrato, two-rotor Leslie, drive |
| `synth:saw_lead/super_pad/brass_stab/sub_bass/pluck` | our analog-style synth | | ours | PolyBLEP oscillators, state-variable low-pass, filter envelope |
| `sfx:reverse_crash`, `sfx:boom` | the kit's crash reversed; a synthesised sub drop | | | transitions into sections |
| `sfz:egtr_clean`, `sfz:egtr_drive` | Emilyguitar (electric) | Karoryfer Samples | CC0 | added 2026-10-16; `egtr_drive` runs it through our amp (drive, 750 Hz push, 5.2 kHz cab roll-off) for power chords |
| `sfz:hollow`, `sfz:hollow_stac` | Black And Green Guitars (green hollowbody: twang, staccato) | Karoryfer Samples | CC0 | the funk chops and city-pop clean parts |
| `sfz:weresax` | Weresax | Karoryfer Samples | CC0 | the horn section's sax and a lead |
| `sfz:swagbass` | Swagbass | Karoryfer Samples | CC0 | mapped at sounding pitch |
| `kit:unruly`, `kit:band`, `kit:break`, `kit:disco` | Unruly Drums (sticks kit), Frankensnare snares | Karoryfer Samples | CC0 | the open hat is the same program with CC4 up; `band` a 14x5 maple snare and glue, `break` a 12x5 steel snare and a sampled-break bus (compression, saturation, 26 kHz resample), `disco` a birch snare, dry and tight |
| `synth:acid/virus_lead/virus_bass/fm_bass/fm_pad` | our synth | | ours | stand-ins for the sound sheet's Virus "Acid", Virus lead and bass, Xpand "Percy FM Bass", Absynth "FM Pad" |

Downloaded and not used: Bear Sax (its dynamics crossfade on CC1 needs `xfin_locc`, which our player doesn't do:
only breath noise sounds) and Caveman Cosmonaut (its main program stacks octaves). Both CC0, in
`instruments/`. The SFZ player now reads CC-switched layers (`loccN`/`hiccN` at `set_ccN` or a given value),
keyswitches (`sw_last`), includes relative to the top file, and skips `*sine`-style generators.

**Credits for anything released with these sounds:** "Drums: MuldjordKit by the DrumGizmo team (CC-BY 4.0).
Piano: Salamander Grand Piano by Alexander Holm (CC-BY 3.0)." (`instruments.credits()` lists them all.)

**Installing on another PC** (what this session did; about 2.9 GB after unpacking and removing unused folders):
- MuldjordKit: `github.com/freepats/muldjordkit/releases` (SFZ+FLAC 7z) to `instruments/MuldjordKit`
- Black And Blue Basses: `github.com/sfzinstruments/karoryfer.black-and-blue-basses/releases` to `instruments/BlackAndBlue`
- jRhodes3d: `git clone https://github.com/sfzinstruments/jlearman.jRhodes3d instruments/jRhodes3d`
- Salamander: `freepats.zenvoid.org/Piano/SalamanderGrandPiano/SalamanderGrandPiano-SFZ+FLAC-V3+20200602.tar.gz`
- Tenor sax: `freepats.zenvoid.org/Reed/TenorSaxophone/TenorSaxophone-SFZ+FLAC-20200717.tar.gz`
- Guitar: `github.com/freepats/electric-guitar-FSBS-clean/releases` (SFZ+FLAC 7z)
- VSCO-2 CE (`github.com/sgossner/VSCO-2-CE`, Strings and Brass) and VCSL (`github.com/sgossner/VCSL`, the
  Conga, Bongos, Triangles, Tambourine 1 and Shaker, Small folders), with a sparse checkout.
- 2026-10-25: the full VCSL (`github.com/sgossner/VCSL/archive/refs/heads/master.zip`, 3.9 GB) and from FreePats
  (`freepats.zenvoid.org`): Ukulele, Button Accordion HN, Clarinet, Recorder, FSS Steel-String Guitar (small), all SFZ,
  in `instruments/FreePats/<name>/` with their LICENSE / readme files.

**Not used, and why:** Virtual Playing Orchestra (only a Google Drive download; VSCO-2 is its CC0 source);
madmom and ADTOF models (non-commercial); Vital (needs an account); Decent Sampler / Kontakt / LABS libraries
(proprietary players).

Sample tuning: `instruments.measure_tuning(key)` measures each sample's pitch against its mapped note and saves
corrections to `assets/tuning/<key>.json`, applied on load. Measured so far: `sfz:hollow` (median +10 cents, worst 30,
corrected), `sfz:rhodes` (median +5 cents, corrected). Piano and bass were measured but left alone (stretch tuning / unreliable low readings).
`sfz:gtr_black`, `sfz:gtr_combo`, `sfz:gtr_black_stac`: Black And Green's black guitar and combo programs (CC0), added
2026-10-17 for the guitar comparison. `synth:epiano_cyn`: an additive electric piano drawn to Color Your Night's measured
overtones (`synths.EPIANOS`).
