# Boss Your Friends: sound-effect tells (what makes a game sound read as cheap or AI-made)

Written 2026-12-14 for the v4 request in `requests/BossYourFriends.md` (user: "another clear tell of ai is improper
sound effects or basic digital sounding effects"). Every BYF effect made in mouthmixer is checked against this list.
The tool `tools/byf_sfx.py` runs the **measured** checks (column 3) on every file and writes them into
`listening/boss-your-friends-sfx-v1/info.json`; the **by-design** checks are met by how each sound is built and are
named in its recipe. Nobody in the build can listen, so the user's ear is the final check.

Research (2026-12-14, practitioner write-ups; few give numbers, so the limits below are ours, set from their
reasoning): AI-audio artefact write-ups (soundverse.ai, "technical factors of audio quality in AI tracks"); a sound
designer's review of Unity Muse SFX (discussions.unity.com); Game Developer "game audio mistakes" and "the power of
pitch shifting"; sfxengine "common game audio mistakes"; Splice on layering (transient / body / tail / sub);
A Sound Effect on classic cartoon sound (Treg Brown). Leads not read: Audiokinetic on UI audio.

## The tells

| # | Tell | Why it reads cheap / AI | Check (M = measured by the tool, D = by design) | Limit |
|---|---|---|---|---|
| 1 | **Basic digital tone on a physical thing** (a sine beep for a click, a synth "boom" for a metal hit) | The user's own tell. A real object makes a noisy, inharmonic, decaying sound, never a pure waveform | D: every physical hit has a recorded layer (CC0 VCSL props: anvil, brake drum, slapstick, timpani, ratchet, woodblock...). M: **tonal purity** = share of energy in the 8 strongest spectrum bins above 150 Hz (above 300 Hz for punches, big hits, boss and merge sounds, whose body is a drum fundamental on purpose) | purity < 0.35 for hits and air (UI wood, chimes and bells may be tonal: they are real instruments) |
| 2 | **Soft or smeared attack** | AI decoders blur onsets; a hit with no transient sounds muffled and late | M: attack = onset (10 % of peak) to -6 dB of the peak, on the 1 ms envelope; crest factor of the first 50 ms | hits: attack <= 8 ms, crest >= 6 dB (the research's 'under ~6 dB = no transient') |
| 3 | **Leading silence** | The game feels laggy: the sound starts after the hit | M: time to the first sample above -40 dB of peak | <= 5 ms (whooshes and risers excepted: they lead in on purpose) |
| 4 | **Start / end clicks, DC offset** | Lazy trimming | M: first and last sample; mean | first/last abs < 0.003; abs(DC) < 0.002 |
| 5 | **Cut or ragged tail** | Generated tails hiss, shimmer, or stop dead | M: level of the last 20 ms vs peak; tail falls (each 50 ms of the last 300 ms quieter than the one before) | last 20 ms <= -45 dB under peak |
| 6 | **Band-limited top** (a wall near 16 kHz) | 32 kHz generators and MP3 sources stop there; real recordings of metal and air do not | M: highest frequency within 60 dB of the spectrum peak, for sounds that should be bright | bright sounds: >= 14 kHz |
| 7 | **One sample, repeated** (or "variants" that are only a pitch change) | The most-cited amateur mistake: repetition fatigue on footsteps, punches, clicks | D: 3-5 variants for frequent sounds, each built from different takes (other round-robin sample, other timing, other layer mix). M: envelope correlation between variants | each pair differs in envelope (corr < 0.97) or in spectrum (1/3-octave levels >= 1 dB apart on average); the game adds its own +/- pitch spread (`vary`) on top |
| 8 | **No layering** (one flat full-band smear) | Pros build transient + body + tail (+ sub for big things), offset by a few ms | D: each recipe lists its layers; hits have >= 2 | layer count in info.json |
| 9 | **Wrong size** | A mech stomp that is light, a jab that is a cannon. Pitch carries size and strength | M: spectral centroid and decay (time to -30 dB) per family; the sub share (< 100 Hz) of big things | boss/disaster: sub share >= 0.15; jab < cross < hook < finisher in decay and sub |
| 10 | **Wrong material** | A rubber "boing" on a punch to a steel mech; a sci-fi beep on a wooden carnival sign | D: material chosen from what is on screen (table below) | named per key |
| 11 | **Mismatched loudness** | A set at random levels sounds amateur; UI louder than hits | M: momentary loudness max (LUFS-M, 400 ms) per file, levelled to its family target with at most 2 dB of limiting on hits (5 dB on beds), all variants of a key at one level | variant spread <= 2 LU; peak <= -1 dBFS; the game then sets each slot's volume from the measured loudness (BYF `tools/sfx_mix.py`) |
| 12 | **Phasey / metallic / swirly high end; steady whine lines** | Decoder artefacts | D: no neural generation anywhere; mono files (no stereo phase); M: narrow spectral lines in the tail | no line > 15 dB over its neighbours in the tail (tonal instruments excepted) |
| 13 | **Stepped pitch glides** | Generated glides are glued segments | D: whistles and sweeps are one continuous varispeed or one continuous chirp | - |
| 14 | **Stock-library sounds you recognise** (the Wilhelm scream, the free-pack "whoosh 3") | Players have heard them in a hundred games | D: no stock SFX packs; props from instrument sample libraries, cut, re-pitched and layered so no source sound plays bare | - |
| 15 | **Too long for how often it plays** | A 1.5 s UI click or a 1 s footstep piles up | M: length per family | UI <= 0.35 s, moves <= 0.6 s, punches <= 0.9 s |
| 16 | **Mixed formats** | Sets that change rate and depth sound disjointed | M: every file 44.1 kHz mono Vorbis | - |
| 17 | **Horror on a kids' game** | BYF is "punchy, funny, cartoon-physical, never horror" | D: no screams, no drones of dread; the roar is a machine, not a monster | - |

## Cartoon / comic-real rules (BYF's look)
- **Exaggerate, don't simulate**: a punch is bigger than a real punch, the KO falls on a slide whistle, a boing flings.
- **Real props, not synthesis**, for anything physical (the cartoon studios used slapsticks, whistles, ratchets, wood
  blocks): here the CC0 VCSL props. Synthesis only where nature is noise (wind, water, fire, sparks) or energy (the
  eye laser), and even then shaped like the real thing (a dispersive "spring" zap, physically-modelled bubbles).
- **Hit, then reaction**: the transient lands on the frame; the comic tail (rattle, wobble, whistle) follows it.
- **Pitched sweeps are smooth and monotonic** (slide whistle up for a launch, down for a fall).

## Materials on screen (what each family must sound like)
| What you see | Material in the sound |
|---|---|
| The deck (diamond-plate steel), Scrapjaw (rusted plates, hydraulics, a jaw, eye lasers) | struck steel (brake drum, anvil), big membranes for weight (timpani, bass drum), scrap rattle, hydraulic hiss |
| Runners (Roblox kids, sneakers, gloves) | rubber + cloth + a skin slap (claps), never a voice scream |
| The carnival tent, the strength tester, cards and stickers (cream panels, ink outlines) | wood (woodblock, slapstick, claves), canvas and card (noise flaps), a real bell, a ratchet |
| Disasters: tornado, meteor, flood, ice age, banana, nuke | air (shaped noise + siren whistle howl), rock (wood and drum knocks pitched down, a guiro grind), water (ocean drum + modelled bubbles), ice (cymbals, triangles, glassy pings), banana (squelch + flexatone), blast (drums + noise + debris) |

## Tuning log
- 2026-12-14, first renders: the checks caught footsteps and landings that were a pitched drum "boop" (purity 0.8-0.9;
  now a rubber-heel noise strike), metal hits that rang like an anvil (now dented-plate crunch under a quieter ring),
  a laser that was mostly a pure zap (now sparks and air over it) and loudness targets that squashed transients through
  the limiter (now at most 2 dB of limiting; the levels follow). Accepted as they are: SlamThud_2 attack 9 ms (a heavy
  body thud), MergeFrostFall_2 purity 0.38 (ice pings are glassy by nature).
