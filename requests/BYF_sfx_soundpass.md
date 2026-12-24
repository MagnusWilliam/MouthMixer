# BYF sound pass: the 18 most-heard stock slots (2026-12-24, game lane SoundPass, Flags.SoundPass115, target v461)

Why: gap 8 of the v459 notes audit. After SfxV1 (v1-v5) about 45 game slots still played Pixabay stock (game
`src/shared/Sounds.luau` FILLED); the owner calls stock / digital effects "a clear tell of ai" and wants every effect from
mouthmixer, made for the current look. The game's `docs/briefs/soundpass_inventory.md` ranks them by how often a player
hears them; this request makes the top 18, with 2-3 takes where a sound recurs many times a minute.

Voice and rules (MAGNUS_LENS line 15): the v1-v6 scrap-metal fight-night carnival; recorded props (VCSL + VSCO 2 CE,
CC0 1.0; the owner's v4 ring-bell pick B and trombone pick A re-used for Victory / LoseSting); synthesis only for air,
water and rumble bodies, always under a recorded layer. Soft wooshes, blunt hits (never a drum or breaking sticks), no
toy / train whistle / slide whistle / christmas bell, pitch follows meaning, carnival flamboyant.

Output: `listening/boss-your-friends-soundpass/<Slot>_<n>.ogg` + `info.json` + `index.md` (the owner's phone sheet).
Built by `tools/byf_sfx_soundpass.py`; checked by `tools/byf_sfx_soundpass_check.py` (length, peak, lead, LUFS-M within
0.6 dB, beep check, sibling + variant distance). Loudness: LUFS-M family ladder (boss -11/-12, break -13..-17, call
-13/-16, move -16/-18, energy -15/-16, success -12..-15); the game sets the in-game level per mix tier.

| slot | takes | max s | LUFS-M | the moment | front / body / tail |
|---|---|---|---|---|---|
| Whoosh | 3 | 0.5 | -18 | boss sweep, missile off its pod, scrap thrown | smooth low-mid air / low 'vvmm' body / faint servo ratchet |
| Crumble | 3 | 1.1 | -13 | debris, tiles, building chunks | slapstick + low wood crack + weight / 5 delayed rock knocks / scrap rattle + grit |
| Clank | 3 | 0.6 | -16 | scrap metal hits | anvil bite / brake-drum ring + slap / short rattle |
| Rumble | 2 | 1.4 | -17 | floor loading up | timpani roll + low noise swell / plate rattle / ratchet groan |
| Boing | 3 | 0.6 | -16 | springs, gadgets, squish | wood thump / flexatone bend up / coil twang |
| Meteor | 3 | 1.5 | -12 | missile / meteor impact | blast + anvil + torn-plate crunch / rock knocks / scrap rain + grit |
| Grind | 2 | 1.2 | -15 | risers, bolts shearing | slowed ratchet teeth + guiro / bowed brake-drum groan rising / grit |
| Countdown | 1 | 0.5 | -16 | 3-2-1 (game climbs the pitch) | woodblock + slapstick on the fight bell |
| Go | 1 | 1.1 | -13 | round GO | fight bell / trumpet + horn up a fourth, timpani / crash |
| LidSlam | 2 | 1.0 | -12 | K.O. top hit, hatch slam | low anvil + brake drum + weight / slap / choked crash + rattle |
| Collapse | 2 | 2.2 | -11 | structure collapse, boss defeat | gong-scrape groan / low blast / 7 rock knocks + long rattle |
| Cheer | 2 | 1.8 | -15 | PLAYERS WIN crowd, buys | brass "hey" stab / 110 real claps swelling / thin-out |
| Victory | 1 | 2.6 | -12 | the winner's sting | ring bell ding-ding-ding / brass C-E-G-C / timpani + crash + crowd |
| LoseSting | 1 | 1.6 | -13 | the losers' sting | trombone "wah" / "waaah" sagging + falling air / soft tom |
| Lever | 2 | 0.55 | -16 | boss ability fire, sticks | ratchet clicks / ka-CHUNK clunk / steam puff |
| Shield | 1 | 0.9 | -16 | spawn shield, visor ignite | air swell + bowed steel rising / warm hum / cymbal glint + air puff |
| Freeze | 2 | 1.2 | -15 | ice | cymbal + slapstick crack / triangle pings / frost crackle + hiss |
| Splash | 2 | 1.2 | -15 | water | slap / spray sheet + gulp / bubbles |

Not made (next pass, in the inventory's rank order): CoreOpen, Wind (needs a seamless loop), Bubble, Sizzle, Wobble,
Geyser, CardDrop, BombHit, Heartbeat, PowerDown, Thunder, the rarer beats, the swim set and the three ambience beds.
