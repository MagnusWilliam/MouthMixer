# Boss Your Friends: every sound in the game, and what happens to it (2026-12-14)

Read from the BYF repo, branch `origin/claude/v11-train` (not edited): `src/shared/Sounds.luau` (the slots and ids),
`src/shared/Feedback.luau` (which beat plays which slot), `CutsceneSfx`, `SoundPassLook`, `CosFxLook`,
`ResultsSceneSound`, `StrengthTesterFx`, `MergeMoveFx` / `MergeSetFx` / `MergeLandFx`, `RunnerMelee`, `CharSounds`,
`docs/audio/SOUND_LIST.md`. Effects in `listening/boss-your-friends-sfx-v1/` (made by `tools/byf_sfx.py`);
checks against `docs/BYF_SFX_TELLS.md`.

**Where the game's sounds come from today:** 59 effect slots + 4 character slots. 57 are Pixabay picks (real
recordings, chosen by title and length, "by-ear check UNVERIFIED"), one is a powerblocks synthesis (Footstep),
RunnerDing is pipeline synthesis. 11 more slots are aliases of those (no own file). Music and stings are mouthmixer.
**The tells this table found** (beyond "not from mouthmixer"): the punch hit is a cartoon `Boing` (rubber on a steel
mech); MERGE! is a mega horn (`Go`); the merge moves borrow generic slots (Geyser, Sizzle, Whoosh, Freeze...) at
random pitch; one sample per slot everywhere (the game only adds a pitch spread); sci-fi UI clicks and "power-up"
risers on a wooden carnival-tent UI; the strength tester borrows the pound, lever, runner ding and cheer.

Verdict key: **A = remade now** (Tier A, file key in the sfx-v1 folder) · **B = remake after launch** · **keep**.
"NEW slot" = the game needs a slot added (the BYF lane wires it); "variants" = the game needs a small Sfx change to
pick one of the files at random (today a slot holds one id: until then upload `_1` only).

## Tier A (made now)
| Key (file) | Replaces slot | Where you hear it | Source today | Verdict |
|---|---|---|---|---|
| PunchJab / PunchCross / PunchHook / PunchFinisher | NEW slots (Feedback `Punch` row plays `Boing` today) | the punch combo landing on Scrapjaw / the pilot | Pixabay cartoon boing | **A**: glove on steel (skin slap, drum body, plate crunch), size rising jab -> finisher |
| PunchSwing | `Whoosh` at pitch 1.3 in RunnerMelee | every punch press (the miss whoosh) | Pixabay "heavy whoosh" (shared with boss sweep) | **A**: short sleeve whoosh, its own slot |
| Jump, DoubleJump, Dash (Slide alias), Land | same | every jump, air jump, dash, landing | Pixabay cartoon jump / whistle / body fall | **A**: sneakers + cloth on a steel deck |
| Footstep | same | every step | powerblocks55 synthesis | **A**: heel noise + plate tick + grit (no drum tone) |
| PoundHit | same | ground pound, counted pound, boss pound, strength-tester pad | Pixabay metal clang | **A** |
| SlamThud | same | grab, merge land, results land / stamp / buzzer | Pixabay | **A** |
| Hurt | same (plays on BossHit) | Scrapjaw takes a hit | Pixabay "hurt sound" (a voice-ish hurt on a robot) | **A**: clang + dented plate + bent-steel groan |
| Knockdown | same | a runner knocked down | Pixabay | **A** |
| Out | same | your own KO | Pixabay cartoon fall | **A**: falling toy-train whistle + flapping air + far poof |
| ReviveUp (UiUnlock alias) | same | revive; cosmetic / level reveal | Pixabay "game respawn" | **A**: glockenspiel arpeggio + air + pop |
| Stomp, Quake, Telegraph, Crackle, Lightning, Roar | same | boss steps, slam/shock/quake/disaster impact, wind-ups + disaster warn, laser charge, eye laser + lightning, roar | Pixabay (robot footstep, cinematic hit, "energy charge", "energy beam", "robotic monster roars") | **A**: struck steel + drums pitched down, ratchet wind-up, spring "slinky" zaps under sparks, a machine roar (not a monster) |
| Siren | same | disaster alarm, phase, enrage, sudden death, boss intro | Pixabay "biohazard alarm" | **A**: a real hand siren + a fire-bell clang |
| Merge | `Go` (the Merge row) | MERGE! | Pixabay mega horn | **A**: swell in, slam at 0.45 s, toy-train toot |
| MergeRockNado ... MergeBombNado (6) | NEW slots (MergeMoveFx plays generic slots today) | the six merge moves | Pixabay generic | **A**: one signature sound each |
| UiTick (CardFlip alias), UiOpen, UiBack, Pop (Emote alias) | same | every tap / nav / chip, open, back, small pops | Pixabay sci-fi UI clicks, pop | **A**: wood, card, xylophone, cheek pop |
| StickerPop | NEW slot (results use Pop / SlamThud stand-ins) | the results card stickers | - | **A** |
| OrbPick, RunnerDing, UiBuy (own slot; alias of OrbPick today) | same | pickups / dodge XP / shop buy, runner orb, purchase | Pixabay key-collect; pipeline synthesis | **A**: glockenspiel + triangle; ka-ching = ratchet drawer + cowbell + glock |
| TesterHit, TesterRise, TesterBell, TesterFail | NEW slots (StrengthTesterFx borrows PoundHit, Lever, RunnerDing, Cheer, Boing, Wobble, Clank) | the lobby strength tester | borrowed | **A**: mallet on pad, ratchet climb, real tubular bell, puck falls back |

## Tier B (after launch, same method)
| Slot | Where | Source today | Plan |
|---|---|---|---|
| Whoosh (boss sweep, ghost move, card hit, results flights) | many | Pixabay heavy whoosh | B: split into sizes |
| Clank, Lever (HeadLock), LidSlam (HatchSlam), CoreOpen (LidOpen), Grind, Crumble, Collapse, PowerDown, MissileLaunch, BombThrow, BombHit, Meteor, Wind, Freeze, Geyser (Fizzle), Splash (SplashIn, Stroke), Thunder, Rumble, Wobble, Boing, Dizzy, Soot, Sizzle, Roll, Shield (EyeIgnite), Ward, Bubble, Blorp | boss parts, disasters, hit reactions, hopper | Pixabay | B: the props and models are in `tools/byf_sfx.py` already (crunch, rattle, wind, splash, bubbles, boom, shatter, squelch) |
| Countdown, Go (Horn), Taunt, TooSlow, Boo, CardDrop, Victory, LoseSting, Heartbeat | round flow, ghosts, results | Pixabay | B: carnival versions (wood countdown, bell + toot Go, a bicycle-horn-free buzzer) |
| Cheer | seated, lap done, strength tester | Pixabay crowd | **keep** until a CC0 crowd recording is found (a synthesized crowd would be a tell) |
| AmbLobby, StormBed, FireBed | beds | Pixabay | B: lobby bed = sky-dock wind + flags + distant carnival, from the wind model |
| BreathLow | swim breath | powerblocks synthesis | B (rare) |
| ClimbOut | Land pick | follows Land | uses the new Land |

## Music (all mouthmixer already)
| Slot | Track | Verdict |
|---|---|---|
| MusicLobby | Scrapyard Lounge (v1) | **keep** (the user likes it); optional carnival-colour A/B `musicLobby_v5` |
| MusicIntro, StingWake, MusicFight/2/3, MusicTrans12/23 | Scrapjaw v4 Option A | **keep** |
| StingDodgersWin, StingBossWins, StingAlarm, StingIntro | v1 stings | **keep** (StingIntro is replaced in the grab by StingWake already) |
Reasons: `listening/boss-your-friends-sfx-v1/notes.md`.
