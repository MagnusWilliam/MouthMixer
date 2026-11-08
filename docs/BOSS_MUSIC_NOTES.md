# Boss music: what makes it work (notes for Boss Your Friends, 2026-11-08)

Research notes behind `tools/boss_your_friends_music.py` (brief: `requests/BossYourFriends.md`). Written from
listening knowledge of the soundtracks, not transcriptions: tempos are approximate, and no melody is copied.

## Terraria (Scott Lloyd Shelly)
- **Rock band + synth/chip lead hybrid.** Driving rock drums and distorted rhythm guitar under a bright synth or
  chiptune-flavoured lead; the retro lead keeps it "game", the band makes it big.
- **Fast and relentless:** roughly 150-180 BPM feel, straight eighth/sixteenth drive in bass and hats; few rests.
- **Short, sequence-built hooks:** a 1-2 bar figure repeated, then moved (sequence up a step or answered with a
  different ending). Easy to hum after one fight.
- **Minor key with heroic major chords** (i - VI - VII - i style moves): urgent but not horror.
- **Arpeggiated synths** fill the space between lead phrases; the loop is ~1-2 minutes with an A/B shape and a fill
  back to the top so it loops without a seam.

## Undertale (Toby Fox)
- **The hook is the boss.** One syncopated, punchy motif (lots of repeated notes, a leap, a quick fall back) stated
  up front and reused everywhere: in stings, in the fight theme and in later variations (leitmotif).
- **Chiptune-ish timbres used as rock instruments:** square/pulse leads, synth brass, snappy drums. Tempos mostly
  ~120-150 BPM, often with a half-time vs double-time feel switch for lift.
- **Character and fun:** cocky rhythms, swagger, a groove under the danger (Spamton / Mettaton style showmanship),
  which suits a "boss your friends" party game far better than horror.
- **Escalation by arrangement, not by new songs:** later/harder versions of a theme add layers, raise the octave,
  thicken drums and add stabs/choir while the tune stays the same.

## Other fitting references (by style only)
- **Mega Man / Sonic boss themes:** short loops (~30-60 s), a clear two-bar riff, power chords + synth, fast drums.
- **Kirby boss themes:** big-band brass stabs + rock; fun, heroic, never scary.
- **Doom (2016) style industrial metal (lightly):** chugging low guitar, metal-clank percussion for the "scrap mech"
  colour, used as texture only so it stays fun.
- **Adaptive layering (as in many modern games):** one song split into stems that line up beat for beat so the game
  can crossfade by phase without a jump.

## Rules taken into the tracks
1. **One 2-bar hook** (E minor, punchy repeated notes, a leap up and a fall), stated in bar 1 of the fight, quoted in
   the lobby, the intro and every sting.
2. **144 BPM, E minor (i - VI - VII with a major V for drive), 32 bars = 53.3 s**, A A' B A form, fill back into bar 1.
3. **Escalation over three stems of one song:** P1 = drums, bass, chip lead, arps, clanks; P2 = + chugging distorted
   guitar, brass stabs, lead doubled; P3 = + choir, synth-brass stabs, lead harmony an octave up, double-kick and
   crashes. Same key, tempo, length, loop point.
4. **Scrap identity:** synthesized anvil/clank/servo percussion in every cue; never dark ambience or horror pads.
5. **Lobby = the same hook relaxed:** E dorian funk at 96 BPM, slap bass, clean funk guitar, rhodes.
