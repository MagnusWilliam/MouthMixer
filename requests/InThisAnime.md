# Music brief: "In this anime…" Episode 1 (3D anime-parody Short, from the Slop Videos session, 2026-11-23)

**What it is:** a 95.75-second vertical comedy Short for YouTube Shorts and Instagram Reels, made in Blender with an
original cast and voiced dialogue. It parodies shonen hero anime: in this world you get the power of whatever you
swallow. A powerless kid swallows the number one hero's hair, nothing happens for ten months, then one giant sneeze
launches a supervillain into the sky. The owner asked for the music to come from MouthMixer instead of library tracks
(their words: no crediting "every single song we use").

**The owner's cautions (2026-11-23):** popular free tracks are "pretty energetic", so the music must change or drop for
important parts and different sections, and must never be "too overpowering". Dialogue runs almost wall to wall.

**What I do with it:** my mix (youtube/anime3d/animatic.py) already puts music on its own bus, 5 dB down under any
voice and about 11 dB down under big sound effects, so write it as underscore: leave the 300 Hz-3 kHz band light,
no lead melody fighting a voice, no vocals, no sampled or imitated existing tunes. Original music only.

## Cue sheet (times are seconds on the episode clock; picture is 24 fps)

| # | In | Out | What is on screen | What the music should do |
|---|---|---|---|---|
| 1 | 0.00 | 15.06 | Narrator: "In this anime, whatever you swallow, you get its power… usually." A neighbour eats a feather and flies off; grandma swallowed a toy bus and is now a bus; our kid swallowed a lightning bug: nothing. | Light, bouncy, tiptoeing comedy: pizzicato or plucked, a sly little hook. Small accents welcome at 2.2 (she shoots into the sky) and 7.3 (grandma goes poof into a bus). Dip to almost nothing at 11.8-14.5 ("And… nothing. I don't even glow a little."), sad-trombone energy without an actual trombone gag. |
| 2 | 15.06 | 38.03 | A mall meet-and-greet with the number one hero, Mister Mighty. "I am here!" at 18.7. He tells the kid he has zero aura, Mom embarrasses the kid, Mighty plucks one hair (32.7) and whispers "…and you gotta swallow" (35.4-38.0). | A bright, cheesy hero-fanfare flavour under cue 1's groove: brassy stab on "I am here!" at 18.7, then settle back so the dialogue carries. A tiny glittery sting at 33.3 as the glowing hair comes out. End on a held, slightly suspicious chord under the whisper; out by 38.0. |
| 3 | 38.03 | 46.30 | "So he swallowed it… and nothing happened. Again." Ten calendar pages tear off (41.3-42.3). "Still no power. Just a tickle in his nose that won't go away…" He walks home at dusk. | Deflated, sparse, a bit lonely: cue 1's hook played slow on one instrument. A quick ticking run for the calendar at 41.3-42.3. Let it thin out toward 46.3. |
| 4 | 46.30 | 71.80 | A caped shadow slides over him (46.3). The villain drops out of the sky and cracks the road at 48.06, "Tremble, puny citizens!" The kid tries to be a hero; the villain, who LOOKS terrifying, scolds him like a disappointed teacher ("Cover your mouth. That is egregiously unsanitary."). The kid keeps almost sneezing: "Ah. Ah. AH!" (66-68), then "…Oh. It's gone." (68.3). Villain: "Good. Now, as I was say-" (69.9). | Over-the-top villain menace, played straight so the scolding is funnier: low brass or organ, a heavy slow pulse, a big downbeat exactly at 48.06. Keep it low and steady under the long dialogue (49.5-65), with a rising, tightening figure through the almost-sneezes (64.7-68.3), a dead stop or a deflating little fall at 68.3, and a cautious restart at 69.9. **Hard out, no tail, by 71.80.** |
| — | 71.80 | 78.70 | The inhale (71.85), the ACHOO on 72.77, the blast hits him at 73.02, he flies away screaming and becomes a twinkle (75.6). The plucked hair spins in the quiet sky (76.0-77.3). | **SILENCE.** No music at all: the sneeze, the scream and the wind have this to themselves. |
| 5 | 78.70 | 85.24 | "…Bless me." (78.72-80.1). Cut to next morning: news on his phone, "the number one hero… for sneezing." Doorbell at 84.2. | Nothing under "Bless me" until 80.2, then a short bright victory fanfare for the news at 80.74 that is a little too grand for what happened, winding down early. Must be clear of the doorbell: out, or one held quiet note, by 84.0. |
| 6 | 85.24 | 95.75 | The front door: Mister Mighty, deflated and skinny in a bathrobe with a "#2" sash, sheepishly asks for his hair back. Kid: "Sure… but you gotta swallow." (92.55-95.75, the last line; the video ends on it). | Small, sheepish, awkward: a limp version of the cue 2 hero fanfare on something feeble (a lone muted trumpet, a kazoo-ish synth, a toy piano). Leave a beat of space before 93.5, and finish with a short button at 95.4-95.75, not a fade. |

Moments that must line up to the frame if hit at all: 18.70, 48.06, 68.31, 80.74, and the out at 71.80.

## What I need back (into `listening/in-this-anime-ep1/`)
- `ep1_music_full.wav`: ONE file, exactly 95.75 s, 48 kHz, starting at clock 0.00 with the silences in place, so I can
  lay it straight under the picture. Around -20 LUFS integrated (my mix sets the final level), true peak under -3 dBFS.
- The six cues as separate WAVs too (`cue1.wav` … `cue6.wav`) with an `info.json` giving each cue's start, end, bpm and
  key, in case I need to re-time one.
- A two-line note on what style you chose and why, and anything you could not do.
- If the app offers several versions, pick the one that best fits "quiet underscore for a comedy", and say which
  others exist: the owner may want to hear alternates.

## Checks I would like you to run before handing back
- The silence 71.80-78.70 really is silence (below -70 dBFS), and nothing rings into it.
- The hit points above land within one frame (42 ms).
- No cue is louder than the others by more than about 3 LU, so the sections do not jump.

Reply to the session that sent this (Slop Videos) when the files are in place, or message it if anything here is
unclear or cannot be done with the current tool. The episode's rough cuts are in
`OneDrive\Projects\Plainkit Business\youtube\out\looktest\` (`ep1_full_animatic.mp4` is the whole episode, older
picture) if you want to check a moment against the picture.
