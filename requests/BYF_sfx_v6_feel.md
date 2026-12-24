# BYF SFX v6 "feel": one sound per moment (2026-12-24, from the v459 feedback audit)

Why: the game reuses Siren for 6 boss moments, "Go" for 4, OrbPick for 4; the boss LASER borrows Lightning; goals claim
and badge award are silent; there is no UI tap layer. Owner: "improper sound effects or basic digital sounding effects"
are an AI tell. So every sound here is built from recorded props (VCSL / VSCO 2 CE, CC0; a few Pixabay takes already in
`Pixabay-BYF/`), in the scrap-metal fight-night carnival voice: clanks, servos, steam, crowd, brass, ratchets, carnival bells.
Synthesis only where nature is energy (the laser hum) and always under a recorded layer.

Output: `listening/boss-your-friends-sfx-v6-feel/<name>_<n>.ogg` + `info.json` + `notes.md`. Built by `tools/byf_sfx_v6_feel.py`.
Loudness: momentary max (LUFS-M, the v1-v5 meter) on the same family ladder as v1-v5 (alarm -13, boss -11, pickup -18,
ui -22, ui_big -19). Peaks under -1 dBFS. No lead silence over 5 ms (the brief allows 50).

## Boss alarm family (shared DNA: the VCSL hand-siren crank + a struck brake-drum "fight bell" + low brass; each one
## leads with a DIFFERENT front so they never blur)

| name | length | feel | moment | front / body / tail | LUFS-M |
|---|---|---|---|---|---|
| phase_change | <= 1.4 s | "ROUND TWO": a fight bell struck twice, siren whoop up, a gear lurching into a new gear | boss phase 1>2, 2>3 (with the camera drop) | brake-drum ding-ding / siren whoop up + horn stab / gear clunk + steam | -12 |
| enrage | <= 1.4 s | angry machine: growling trombone buzz, ratchet cranked hard, a steam burst | boss enrage | trombone buzz + overdriven low siren / ratchet / steam hiss burst + anvil | -12 |
| boss_intro_sting | <= 1.5 s | the big reveal hit: brass chord stab on a gong and timpani, siren falling away | boss intro title card | timpani + gong + horn/trombone/tuba stab / siren fall / gong bloom | -11 |
| ultimate_charge | <= 1.5 s | winding up something terrible: ratchet cranking faster, bowed steel and siren climbing, lock clank at the top | boss ultimate wind-up | ratchet accel / bowed brake drum + siren glide up + hiss build / clank | -13 |
| sudden_death | <= 1.5 s | the clock strikes: two heavy tower-bell tolls, low tuba, siren sinking | sudden death starts | tubular bell low x2 + brake drum / tuba + bass drum heartbeat / siren fall | -12 |
| overheat | <= 1.3 s | boiler blowing: steam-whistle shriek, hiss, hot metal pinging | boss overheat (stunned) | toy train whistle shriek / hiss / anvil pings + rattle | -14 |

## Calls and goes

| name | length | feel | moment | layers | LUFS-M |
|---|---|---|---|---|---|
| rematch_vote | <= 0.45 s | a ticket punched + a small carnival bell: "I'm in again" | rematch vote press | slapstick + claves punch / hand bell tick | -19 |
| merge_go | <= 0.8 s | a heavy lever pulled: ka-CHUNK, steam puff, a short brass blat | the MERGE button press (before the Merge move sound) | ratchet + slapstick + anvil / trombone short / steam | -16 |
| disaster_call_hit | <= 1.2 s | a news-flash hit: trumpet stab on a timpani + crash, alarm bell rattle | a disaster is announced | timpani + crash + trumpet stac chord / brake-drum bell roll | -12 |

## Successes and buys

| name | length | feel | moment | layers | LUFS-M |
|---|---|---|---|---|---|
| dodge_success | <= 0.25 s, 4 variants | crisp, satisfying "swish-tink": the most frequent success, never tiring | dodging a boss attack (streak pitch is in code) | short air swish + agogo/finger-cymbal tink, pitch and take vary | -19 |
| shop_buy | <= 0.9 s, 2 variants | cash register: drawer crank, register bell, coins, drawer slam, a carnival bell on top | shop purchase confirm | ratchet + bell_ding + sleigh-bell coins + wood thunk + hand bell | -17 |
| queue_join | <= 0.4 s, 2 variants | a turnstile click-clunk | joining the boss queue | ratchet click + wood knock + cowbell tick | -19 |
| goals_claim | <= 1.2 s | a ticket stamp + a small 3-note fanfare | goals / quests claim | slapstick + bass-drum thud + paper / trumpet stac 3 notes up | -17 |
| badge_award | <= 1.5 s | a brass medal clanked onto a chest + a short crowd cheer | badge award toast | anvil + finger cymbal + cowbell medal clank / horn note / applause from many real claps | -16 |

## The boss laser (replaces the borrowed Lightning)

| name | length | feel | moment | layers | LUFS-M |
|---|---|---|---|---|---|
| laser_charge | <= 1.1 s | eye-cannon spooling up: servo whir climbing, bowed steel, sparks thickening | laser charge | servo (ratchet + hum) + bowed brake drum glide up + crackle grow | -15 |
| laser_beam_loop | 2.0 s seamless loop | a steady, angry beam: buzzing steel drone, sizzle, low hum | while the beam is on (Looped) | bowed brake drum drone + modulated hum + crackle sizzle, seam crossfaded | -16 |
| laser_end | <= 0.7 s | power-down: steel whine dropping, steam sigh, a cooling clank | beam stops | glide down + hiss + anvil clank + crackle fade | -16 |

## UI layer (default press sound + specials)

| name | length | feel | moment | layers | LUFS-M |
|---|---|---|---|---|---|
| ui_tap | <= 0.12 s, 3 variants | soft physical click: a toy switch, press + release | default sound for every button press (UiPress) | claves/woodblock micro-tick + noise snap, 3 takes | -23 |
| ui_back | <= 0.18 s, 2 variants | the same switch, lower and duller, a little thunk | back / close | lower wood knock + softer snap | -22 |
| ui_tab_switch | <= 0.18 s, 2 variants | a card flick between tabs | tab switch | paper flick + small click | -22 |
| ui_equip | <= 0.3 s, 2 variants | a clip-on snap: a carabiner / buckle clicking shut | locker equip | metal latch double click + finger cymbal glint + slap | -20 |

dash_whoosh: not made. The v3 Dash (option E) is the user's own pick; nothing in the audit says it fails.
