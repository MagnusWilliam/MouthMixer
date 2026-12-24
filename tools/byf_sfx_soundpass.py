"""Boss Your Friends sound pass (lane SoundPass, game Flags.SoundPass115): the 18 most-heard slots that still play
Pixabay stock in the game (requests/BYF_sfx_soundpass.md, ranked by the game's docs/briefs/soundpass_inventory.md).

Same voice and method as v1-v6: recorded props (VCSL + VSCO 2 CE, CC0 1.0; the owner's v4 picks re-used where the lens
names them), cut, re-pitched and layered (front + body + tail). Synthesis only for air / water / rumble bodies (shaped
noise, the modelled bubbles) and always under a recorded layer. Lens (MAGNUS_LENS line 15): energy over literal; soft
wooshes, blunt hits (never a drum or sticks), no toy / train whistle / slide whistle / christmas bell, pitch follows
meaning (rise up, fail down, a win dings), carnival flamboyant.

Output (git-ignored): listening/boss-your-friends-soundpass/<Slot>_<n>.ogg + info.json (+ notes.md / index.md by hand)
Usage: python tools/byf_sfx_soundpass.py [Slot ...]   (no names = all)
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import byf_sfx_v6_feel as F6  # noqa: E402  (also holds peaks under -1.6 dBFS for the OGG encode)
import byf_sfx_v4 as V4  # noqa: E402
from mouthmixer.arrange.render import write_audio  # noqa: E402

B, W, SP, SR = F6.B, F6.W, F6.SP, F6.SR
V3 = V4.V3
OUT = B.ROOT / "listening" / "boss-your-friends-soundpass"
LICENCE = ("VCSL + VSCO 2 CE samples: CC0 1.0 (Versilian Studios); Pixabay-BYF/bell_opening.mp3 (the owner's v4 B ring "
           "bell pick): Pixabay Content Licence; synthesis + arrangement: original (mouthmixer tools/byf_sfx_soundpass.py)")


def grit(sec, rng, lo=500, hi=6000, tau=0.08):
    """Dust and grit falling off a break: band noise with a quick attack and a slow thin-out."""
    return B.dec(B.bp(rng.standard_normal(int(sec * SR)), lo, hi), tau) * np.minimum(1, B.t(sec) / 0.004)


def lowbody(rng, v, r=0.6, cut=500):
    """The weight under a big hit: a bass drum + timpani pitched down and low-passed (felt more than heard)."""
    return B.mix(0.8, (B.lp(B.pitch(B.S("bd", rng, k=v), r), cut), 0, 0),
                 (B.lp(B.pitch(B.S("timp", rng, k=v), r * 1.1), cut * 1.6), 0, -3))


# ---------------------------------------------------------------- moves and air
def r_whoosh(rng, v):
    """A heavy steel arm / a missile / a scrap bomb through the air: a smooth low-mid woosh (no cloth flutter, the
    v1 lesson) with a deeper 'vvmm' body and a faint servo-ratchet under it, so it reads as metal, not a sword."""
    L = [0.42, 0.36, 0.48][v % 3]
    top = [1500, 1900, 1300][v % 3]
    servo = B.lp(B.pitch(B.S("ratchet", rng, k=v), 0.55), 1800)[: int(L * SR)]
    return B.mix(L, (W.air(L, 220, top, rng, 0.5, 0.8, 0.7, 6500), 0, 0),
                 (W.air(L, 90, 260, rng, 0.5, 0.6, 0.5, 900), 0, -5), (servo, 0.02, -24))


# ---------------------------------------------------------------- breaking things
def r_crumble(rng, v):
    """Masonry and scrap bursting apart: a blunt crack (slapstick + low wood knock) with real weight under it, chunks
    knocking down (re-pitched wood + timpani 'rock knocks'), a steel scrap shower and grit thinning out."""
    L = 1.1
    knocks = []
    for i in range(5):
        knocks.append((B.rock_knock(rng), 0.05 + rng.exponential(0.12) + 0.04 * i, -6 - 2 * i))
    return B.verb(B.sat(B.mix(L, (B.pitch(B.S("slap", rng, k=v), 0.7), 0, -2),
                              (B.lp(B.pitch(B.S("wood", rng, k=v), 0.35), 2500), 0, -3), (lowbody(rng, v, 0.7), 0, -2),
                              (B.crunch(rng, 0.35, 200, 8000, 0.07, 6), 0, -5), *knocks,
                              (B.rattle(0.9, rng, 34, 1.3, 2.6), 0.04, -11), (grit(1.0, rng, 400, 5000, 0.25), 0.02, -12)),
                      1.25), 0.4, 0.08)


def r_clank(rng, v):
    """A chunk of scrap steel hitting metal: a blunt anvil bite + a low brake-drum ring + a slap, a short rattle."""
    r = [0.75, 0.85, 0.66][v % 3]
    return B.verb(B.mix(0.6, (B.dec(B.pitch(B.S("anvil", rng, k=v), r), 0.09), 0, 0),
                        (B.dec(B.pitch(B.S("brake", rng, k=v), r * 0.8), 0.18), 0.002, -6),
                        (B.pitch(B.S("slap", rng, k=v), 0.8), 0, -7), (B.lp(B.pitch(B.S("bd", rng, k=v), 1.3), 600), 0, -8),
                        (B.crunch(rng, 0.12, 400, 8000, 0.025, 4), 0, -10), (B.rattle(0.3, rng, 30, 2.0, 3.2), 0.03, -18)),
                  0.3, 0.06)


def r_rumble(rng, v):
    """The floor loading up: a low earth rumble (shaped noise) with the deck plates rattling and a slow ratchet
    groan, swelling in and out."""
    L = 1.4
    tt = B.t(L)
    swell = np.sin(np.pi * np.clip(tt / L, 0, 1)) ** 0.8
    rum = B.lp(rng.standard_normal(len(tt)), 110, 4) * swell
    groan = B.lp(B.pitch(B.S("ratchet", rng, k=v), 0.4), 900)
    plates = B.lp(B.rattle(L, rng, 22, 0.9, 1.6, tau=L), 3500) * swell
    roll = B.lp(B.pitch(B.S("timp", rng, k=v), 0.55), 400)
    return B.mix(L, (rum, 0, 0), (plates, 0, -9), (B.cut(groan, L, 0.5), 0.15, -14), (roll, 0, -6), (roll, 0.35, -9))


def r_boing(rng, v):
    """A big carnival spring: a flexatone 'boing' bending up then wobbling down over a dull wood thump and the
    spring's own twang (a struck coil's dispersion), not a toy."""
    fx = B.S("flex", rng, k=v)
    fx = B.cut(B.glide(fx[: int(0.9 * SR)], 0.85, 1.25 - 0.05 * v), 0.5, 0.4)
    coil = B.zap(rng, 0.4, 0.62, 50, 2, 0.05)
    return B.verb(B.mix(0.6, (B.lp(B.pitch(B.S("wood", rng, k=v), 0.5), 2200), 0, -2), (fx, 0.01, 0),
                        (B.lp(B.pitch(B.S("bd", rng, k=v), 1.5), 500), 0, -6), (coil, 0.01, -12)), 0.3, 0.06)


def r_meteor(rng, v):
    """A missile / meteor striking the deck: a blunt blast (drum body + burst + gong bloom), torn plate crunch,
    chunks and scrap raining back down."""
    y = B.mix(1.5, (B.boom(rng, 0.55 + 0.1 * v, 1.2), 0, -2), (B.crunch(rng, 0.3, 300, 9000, 0.06, 6), 0, -1),
              (B.dec(B.pitch(B.S("anvil", rng, k=v), 0.7), 0.1), 0, -6),
              (B.rock_knock(rng), 0.12, -9), (B.rock_knock(rng), 0.25, -12),
              (B.rattle(1.0, rng, 30, 1.4, 2.8), 0.06, -10), (grit(1.2, rng, 600, 7000, 0.3), 0.03, -12))
    return B.verb(y, 0.5, 0.1)


def r_grind(rng, v):
    """Steel grinding up out of the floor: a slowed ratchet + guiro scrape (the teeth), a bowed brake-drum groan
    climbing (pitch up = it rises), grit."""
    L = 1.2
    teeth = B.cut(B.glide(B.S("ratchet", rng, k=v), 0.5, 0.75), L, 0.3)
    scrape = B.cut(B.lp(B.pitch(B.S("guiro", rng, k=v), 0.5), 3000), L, 0.3)
    groan = B.cut(B.glide(B.S("brake_bow", rng, k=v), 0.45, 0.62), L, 0.35)
    return B.mix(L, (teeth, 0, 0), (scrape, 0.05, -6), (groan, 0, -8), (grit(L, rng, 700, 5000, 0.5), 0, -14),
                 (B.lp(B.pitch(B.S("timp", rng, k=v), 0.6), 400), 0, -8))


def r_lever(rng, v):
    """A heavy lever thrown: a ratchet click-click, then a ka-CHUNK (slapstick + low wood + anvil bite), a steam puff."""
    clicks = B.pitch(B.S("ratchet_fast", rng, k=v), 1.1)[: int(0.12 * SR)]
    return B.verb(B.sat(B.mix(0.55, (clicks, 0, -8), (F6.clunk(rng, v, 0.9 - 0.1 * v), 0.1, 0),
                              (B.hiss(0.25, rng, 0.01, 0.08, 2500, 8000), 0.14, -16)), 1.3), 0.3, 0.05)


def r_lidslam(rng, v):
    """A heavy steel hatch slammed shut: a big blunt anvil + brake-drum bite, a body thump, a short cymbal crash
    choked fast, the frame rattling."""
    return B.verb(B.sat(B.mix(1.0, (B.dec(B.pitch(B.S("anvil", rng, k=v), 0.5), 0.12), 0, 0),
                              (B.dec(B.pitch(B.S("brake", rng, k=v), 0.55), 0.25), 0.001, -4), (lowbody(rng, v, 0.75), 0, -1),
                              (B.pitch(B.S("slap", rng, k=v), 0.75), 0, -5),
                              (B.dec(B.cut(B.pitch(B.S("crash", rng, k=v), 0.9), 0.4), 0.09), 0.005, -11),
                              (B.rattle(0.5, rng, 35, 1.6, 2.8), 0.03, -14)), 1.2), 0.45, 0.09)


def r_collapse(rng, v):
    """A whole structure letting go: a heavy blast, the frame's steel groaning (gong scrape pitched down), a long
    shower of chunks and scrap, a low tail."""
    knocks = [(B.rock_knock(rng), 0.15 + 0.11 * i + rng.uniform(0, 0.06), -5 - 1.5 * i) for i in range(7)]
    groan = B.cut(B.pitch(B.S("gong_scrape", rng, k=v), 0.5), 1.2, 0.4)
    knocks = [(k, at + 0.22, g) for k, at, g in knocks]
    y = B.mix(2.2, (groan, 0, -3), (B.lp(B.boom(rng, 1.3, 1.95), 1500), 0.22, 0), *knocks,
              (B.rattle(1.6, rng, 40, 1.2, 2.6), 0.1, -9), (grit(2.0, rng, 400, 6000, 0.6), 0.05, -11),
              (B.crunch(rng, 0.5, 150, 6000, 0.1, 6), 0.22, -6))
    return B.verb(y, 0.6, 0.12)


# ---------------------------------------------------------------- energy, ice, water
def r_shield(rng, v):
    """A spawn shield snapping on: a bowed brake drum gliding up (rise = it powers on), a soft warm hum under it
    (the orb's two-layer hum, the owner's v4 B), a finger-cymbal glint and a puff of air at the top."""
    L = 0.9
    tt = B.t(L)
    bow = B.cut(B.glide(B.S("brake_bow", rng, k=v), 0.8, 1.35), L, 0.4)
    env = np.minimum(1, tt / 0.25) * np.exp(-np.maximum(0, tt - 0.3) / 0.25)
    hum = V4.hum(tt, 220 * (1 + 0.3 * np.minimum(1, tt / 0.3)), rng) * env
    glint = B.dec(B.pitch(B.S("fingc", rng, k=v), 1.2), 0.3)
    return B.verb(B.mix(L, (bow, 0, -3), (hum, 0, -12), (glint, 0.28, -5),
                        (W.air(0.4, 400, 2500, rng, 0.75, 0.8, 0.7, 8000), 0, -3),
                        (W.air(0.4, 900, 4000, rng, 0.15, 0.9, 0.6, 9000), 0.28, -2),
                        (B.hiss(0.5, rng, 0.01, 0.15, 3000, 10000), 0.28, -9)), 0.45, 0.12)


def r_freeze(rng, v):
    """Ice snapping over: a crack (cymbal + slapstick), glassy triangle pings, a frosty crackle and a cold hiss."""
    return B.verb(B.mix(1.2, (B.shatter(rng, 1.1), 0, 0), (B.pitch(B.S("slap", rng, k=v), 1.3), 0, -6),
                        (B.hiss(1.0, rng, 0.05, 0.4, 4000, 11000), 0.05, -14)), 0.5, 0.12)


def r_splash(rng, v):
    """A body / a wave hitting water: the modelled slap, spray sheet, gulp and bubbles, a wood thump for weight."""
    return B.mix(1.2, (B.splash(rng, 0.9 + 0.2 * v, 1.2), 0, 0), (B.lp(B.pitch(B.S("wood", rng, k=v), 0.4), 1500), 0, -12))


# ---------------------------------------------------------------- round calls and stings
def r_countdown(rng, v):
    """3-2-1 (the game climbs the pitch per number): a struck brake-drum fight bell + a woodblock knock, short."""
    return B.verb(B.sat(B.mix(0.5, (F6.fightbell(rng, v, 1.15, 0.16), 0, -5), (B.pitch(B.S("wood", rng, k=v), 0.8), 0, 0),
                        (B.pitch(B.S("slap", rng, k=v), 0.9), 0, -5), (B.crunch(rng, 0.08, 500, 9000, 0.015, 3), 0, -9),
                        (B.lp(B.pitch(B.S("bd", rng, k=v), 1.4), 500), 0, -8)), 1.5), 0.35, 0.08)


def r_go(rng, v):
    """FIGHT! a carnival 'GO': the fight bell struck, a trumpet + horn fanfare jumping up a fourth (rise = go), a
    timpani hit and a crash."""
    bell = F6.fightbell(rng, v, 1.3, 0.35)
    tr1 = B.dec(F6.vnote("Brass/Trumpet/stac", 67, k=0), 0.18)
    tr2 = B.dec(F6.vnote("Brass/Trumpet/stac", 72, k=1), 0.45)
    hn = B.dec(F6.vnote("Brass/F Horn/stac", 60, k=0), 0.45)
    return B.verb(B.mix(1.1, (bell, 0, -2), (B.pitch(B.S("timp", rng, k=v), 0.8), 0.12, -3), (tr1, 0.0, -2),
                        (tr2, 0.12, 0), (hn, 0.12, -5), (B.cut(B.pitch(B.S("crash", rng, k=v), 1.1), 0.8), 0.12, -10)),
                  0.45, 0.1)


def r_cheer(rng, v):
    """The crowd on a win: many real claps swelling, a brass 'hey!' stab, a cowbell rattle."""
    stab = [(B.dec(F6.vnote("Brass/F Horn/stac", m, k=i), 0.4), 0.02, g) for i, (m, g) in enumerate(((60 + 2 * v, -3), (64 + 2 * v, -5), (67 + 2 * v, -6)))]
    return B.verb(B.mix(1.8, (F6.applause(1.7, rng, 110), 0, 0), *stab,
                        (B.dec(B.pitch(B.S("cowbell", rng, k=v), 1.0), 0.12), 0.0, -12)), 0.5, 0.1)


def r_victory(rng, v):
    """A win: the owner's ring bell ding-ding-ding, a flamboyant brass fanfare climbing (C-E-G-C), timpani + crash
    on the top note, the crowd under it."""
    bell = V4.testerbell_b(rng, 0)
    notes = [(60, 0.0, 0.16), (64, 0.14, 0.16), (67, 0.28, 0.16), (72, 0.44, 0.9)]
    fan = []
    for i, (m, at, tau) in enumerate(notes):
        fan.append((B.dec(F6.vnote("Brass/Trumpet/stac", m, k=i), tau), 0.25 + at, -1 if i == 3 else -3))
        fan.append((B.dec(F6.vnote("Brass/F Horn/stac", m - 12, k=i), tau), 0.25 + at, -7))
    return B.verb(B.mix(2.6, (bell, 0, -3), *fan, (B.pitch(B.S("timp", rng, k=v), 0.7), 0.69, -2),
                        (B.cut(B.pitch(B.S("crash", rng, k=v), 1.0), 1.4), 0.69, -9),
                        (F6.applause(1.8, rng, 90), 0.7, -7)), 0.5, 0.12)


def r_losesting(rng, v):
    """A funny loss: two trombone notes down, the second long and sagging (the owner's v4 'wah... waaah' pick A),
    a soft wood knock on each."""
    y = V4.testerfail_a(rng, 1)
    sag = W.air(1.0, 700, 180, rng, 0.15, 1.0, 0.6, 3000)  # the air going out of it, falling
    return B.mix(1.6, (y, 0, 0), (B.lp(B.pitch(B.S("wood", rng, k=v), 0.5), 2000), 0, -8),
                 (B.lp(B.pitch(B.S("wood", rng, k=v + 1), 0.4), 1800), 0.47, -6), (sag, 0.47, -9),
                 (B.lp(B.pitch(B.S("tom", rng, k=v), 0.8), 700), 1.38, -8))


# ---------------------------------------------------------------- the catalogue
# Slot, recipe, variants, max seconds, LUFS-M target (the v1-v6 family ladder), family, where it plays
K = [
    ("Whoosh", r_whoosh, 3, 0.5, -18, "move", "boss arm sweep, each missile off its pod, scrap bomb thrown, ghost glide"),
    ("Crumble", r_crumble, 3, 1.1, -13, "break", "debris, tiles breaking, building pieces bursting apart, scrap landing"),
    ("Clank", r_clank, 3, 0.6, -16, "break", "scrap metal hits (bomb drop, hopper, intro parts snapping on)"),
    ("Rumble", r_rumble, 2, 1.4, -17, "break", "the floor loading up before a slam / riser / disaster"),
    ("Boing", r_boing, 3, 0.6, -16, "move", "springs: gadgets, spat back out, banana slip, squish"),
    ("Meteor", r_meteor, 3, 1.5, -12, "boss", "boss missile impact, meteor shower hits"),
    ("Grind", r_grind, 2, 1.2, -15, "break", "a riser grinding up, structures' bolts shearing, intro arm servos"),
    ("Countdown", r_countdown, 1, 0.5, -16, "call", "3-2-1 before a round (pitch climbs in code), queue countdown"),
    ("Go", r_go, 1, 1.1, -13, "call", "round GO, tutorial GO, flex GO"),
    ("LidSlam", r_lidslam, 2, 1.0, -12, "boss", "the K.O. top hit, countdown slam, power shield pop, hatch slam"),
    ("Collapse", r_collapse, 2, 2.2, -11, "boss", "a structure / riser collapsing, boss defeat collapse, nuke impact"),
    ("Cheer", r_cheer, 2, 1.8, -15, "success", "PLAYERS WIN crowd, rank-ups, seated, big buys"),
    ("Victory", r_victory, 1, 2.6, -12, "success", "the winner's sting (boss win / practice win / tutorial win)"),
    ("LoseSting", r_losesting, 1, 1.6, -13, "success", "the loser's sting at the round end"),
    ("Lever", r_lever, 2, 0.55, -16, "call", "boss ability fire, cockpit sticks, levers, head lock"),
    ("Shield", r_shield, 1, 0.9, -16, "energy", "spawn shield on, laser sting, rally shield reward"),
    ("Freeze", r_freeze, 2, 1.2, -15, "energy", "ice age, frost-fall, the K.O. freeze 'shing'"),
    ("Splash", r_splash, 2, 1.2, -15, "energy", "flood waves, landing in water, tidal hits"),
]


def main(only):
    OUT.mkdir(parents=True, exist_ok=True)
    ip = OUT / "info.json"
    info = json.loads(ip.read_text()) if ip.exists() and only else {}
    for name, fn, nv, mx, target, fam, moment in K:
        if only and name not in only:
            continue
        B.USED.clear()
        rows = []
        for v in range(nv):
            rng = np.random.default_rng(11500 + 37 * v + sum(map(ord, name)))
            y = B.finish(F6.fit(fn(rng, v), mx), target, 6.0)
            if len(y) / SR > mx:
                y = F6.fit(y.astype(np.float64), mx).astype(np.float32)
            if np.abs(y).max() > B.db(-1.5):
                y = B.limit(y.astype(np.float64)).astype(np.float32)
            f = f"{name}_{v + 1}.ogg"
            write_audio(y[None], OUT / f)
            m = B.measure(y.astype(np.float64), 300)
            sp, _ = SP.check(y.astype(np.float64))
            rows.append({"file": f, "seconds": round(len(y) / SR, 3), "peak_db": m["peak_db"], "lufs_m_max": m["lufs_m_max"],
                         "lead_ms": round(F6.lead_ms(y), 1), "clipped": bool(np.abs(y).max() >= 0.999),
                         "tail_db": m["tail_db"], "centroid_hz": m["centroid_hz"], "spec_line": sp["line"],
                         "spec_flut": sp["flut"]})
        info[name] = {"moment": moment, "family": fam, "max_seconds": mx, "lufs_m_target": target,
                      "doc": (fn.__doc__ or "").strip().replace("\n    ", " "), "variants": rows,
                      "sources": sorted(B.USED), "licence": LICENCE}
        print(name, [(r["seconds"], r["lufs_m_max"], r["peak_db"], r["lead_ms"], r["spec_line"]) for r in rows], flush=True)
    ip.write_text(json.dumps(info, indent=1))
    return info


if __name__ == "__main__":
    main(sys.argv[1:])
