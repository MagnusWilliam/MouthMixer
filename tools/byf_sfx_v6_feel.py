"""Boss Your Friends sound effects v6 "feel": one sound per moment (requests/BYF_sfx_v6_feel.md, from the v459 audit).

The game reuses Siren / Go / OrbPick for many moments, the boss laser borrows Lightning, goals and badges are silent and
there is no UI tap layer. These fill those slots in the v1-v5 voice: recorded props (VCSL + VSCO 2 CE, CC0 1.0; one
Pixabay take already in Pixabay-BYF/), cut, re-pitched and layered (front + body + tail). Synthesis only for energy (the
laser hum, air) and always under a recorded layer.

Output (git-ignored): listening/boss-your-friends-sfx-v6-feel/<name>_<n>.ogg + info.json (+ notes.md, written by hand)
Usage: python tools/byf_sfx_v6_feel.py [name ...]   (no names = all)
"""
import json
import re
import sys
from glob import glob
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import byf_sfx as B  # noqa: E402
import byf_sfx_spec as SP  # noqa: E402
import byf_sfx_v2 as W  # noqa: E402
from mouthmixer.arrange.render import write_audio  # noqa: E402

_limit = B.limit
B.limit = lambda x, ceiling_db=-1.6: _limit(x, ceiling_db)  # OGG encoding overshoots ~0.2 dB: hold peaks lower

SR = B.SR
OUT = B.ROOT / "listening" / "boss-your-friends-sfx-v6-feel"
PX = B.V.parent / "Pixabay-BYF"
ST = B.ST
B.LIB.update({
    "agogo": (ST + "Agogo Bells", "Agogo_High*.wav"), "fingc": (ST + "Finger Cymbals", "*.wav"),
    "sleigh": (ST + "Sleigh Bells", "Sleighbells_Hit*.wav"), "sleigh_shake": (ST + "Sleigh Bells", "*shake*.wav"),
    "hbell": (ST + "Hand Bells, Nepalese", "HB_*.wav"), "train_sus": (B.TW, "*Sus*.wav"),
    "train_double": (B.TW, "*Double*.wav"), "train_med": (B.TW, "*Med*.wav"),
})
LICENCE = ("VCSL + VSCO 2 CE samples: CC0 1.0 (Versilian Studios); Pixabay-BYF/bell_ding.mp3: Pixabay Content Licence "
           "(freesound_community, film-special-effects-ding-101492); synthesis + arrangement: original "
           "(mouthmixer tools/byf_sfx_v6_feel.py)")


# ---------------------------------------------------------------- helpers
def vnote(folder, want, k=0, loud=True):
    """A pitched VSCO 2 CE take (brass): the nearest sampled note re-pitched to `want` (midi)."""
    fs = sorted(glob(str(W.VS / folder / "*.wav")))
    notes = {}
    for f in fs:
        m = re.search(r"_([A-G]#?\d)_", Path(f).name)
        if m:
            notes.setdefault(B.midi(m.group(1)), []).append(f)
    best = min(notes, key=lambda n: abs(n - want))
    takes = notes[best]
    if loud:
        hi = [f for f in takes if "_v3" in f] or [f for f in takes if "_v2" in f] or takes
        takes = hi
    f = takes[k % len(takes)]
    B.USED.add("VSCO-2-CE/" + str(Path(f).relative_to(W.VS)).replace("\\", "/"))
    return B.pitch(B.load(f).copy(), 2 ** ((want - best) / 12))


def px(name):
    B.USED.add(f"Pixabay-BYF/{name}.mp3")
    return B.load(str(PX / f"{name}.mp3")).copy()


def applause(sec, rng, n=70, peak=0.25):
    """A small crowd cheering: many real claps (round-robin takes, each re-pitched and placed by a swell envelope:
    fast rise, slow thin-out) over a soft band of crowd air."""
    out = np.zeros(int(sec * SR))
    times = np.sort(rng.beta(1.6, 3.2, n) * sec * 0.85 + rng.uniform(0, peak * 0.3, n) * 0)
    for i, st in enumerate(times):
        c = B.pitch(B.S("claps", rng, k=int(rng.integers(0, 99))), rng.uniform(0.8, 1.25))
        c = B.dec(c, rng.uniform(0.03, 0.06))[: int(0.12 * SR)]
        j = int(st * SR)
        c = c[: len(out) - j]
        out[j:j + len(c)] += B.norm(c) * rng.uniform(0.3, 1.0) * (1 - st / sec) ** 1.2  # the cheer thins out, no late lone clap
    u = np.arange(len(out)) / len(out)
    air = W.air(sec, 500, 2200, rng, 0.25, 0.5, 0.5, 4000) * (np.sin(np.pi * np.clip(u / 0.8, 0, 1)) ** 0.8)
    return B.mix(sec, (out, 0, 0), (air, 0, -16))


def fit(y, sec):
    """Hold a sound to its moment's length: a cosine fade over the last 25 % if it runs past `sec`."""
    n = int(sec * SR)
    if len(y) <= n:
        return y
    y = y[:n].copy()
    f = n // 4
    y[-f:] *= np.cos(np.linspace(0, np.pi / 2, f)) ** 2
    return y


def clunk(rng, v, r=1.0):
    """A gear / lever clunk: slapstick crack + a low wood knock + a short anvil bite."""
    return B.mix(0.35, (B.S("slap", rng, k=v), 0, 0), (B.lp(B.pitch(B.S("wood", rng, k=v), 0.45 * r), 2500), 0, -3),
                 (B.dec(B.pitch(B.S("anvil", rng, k=v), 0.7 * r), 0.06), 0.002, -9),
                 (B.lp(B.pitch(B.S("bd", rng, k=v), 1.3), 500), 0, -6))


def fightbell(rng, v, r=1.25, tau=0.45):
    return B.dec(B.pitch(B.S("brake", rng, k=v), r), tau)


def siren(rng, v, r0, r1, sec):
    return B.cut(B.glide(B.S("siren", rng, k=v), r0, r1), sec, 0.35)


# ---------------------------------------------------------------- boss alarm family
def r_phase(rng, v):
    """ROUND TWO: fight bell ding-ding, a siren whoop up, a horn stab, a gear lurching into its new gear."""
    bell = fightbell(rng, v, 1.3, 0.35)
    whoop = siren(rng, v + 1, 0.7, 1.15, 0.7)
    horn = B.dec(vnote("Brass/F Horn/stac", 50, k=v), 0.25)
    horn5 = B.dec(vnote("Brass/F Horn/stac", 57, k=v + 1), 0.25)
    return B.verb(B.mix(1.4, (bell, 0, 0), (bell, 0.17, -2), (whoop, 0.3, -6), (horn, 0.34, -4), (horn5, 0.34, -7),
                        (clunk(rng, v, 0.8), 0.34, -3), (B.hiss(0.4, rng, 0.02, 0.18), 0.4, -15),
                        (B.lp(B.pitch(B.S("timp", rng, k=v), 0.75), 900), 0.34, -6)), 0.45, 0.1)


def r_enrage(rng, v):
    """Angry machine: a growling trombone buzz, the siren dragged low and overdriven, the ratchet cranked hard,
    a steam burst and anvil bites."""
    growl = B.sat(B.cut(W.SV(W.TBN + "Buzz", "Trombone_Buzz_*.wav", k=v), 1.1, 0.4), 2.2)
    howl = B.sat(siren(rng, v, 0.55, 0.75, 1.1), 2.5)
    crank = B.pitch(B.S("ratchet_fast", rng, k=v), 0.9)[: int(0.7 * SR)]
    steam = B.hiss(0.6, rng, 0.005, 0.25, 1800, 9000)
    return B.verb(B.lp(B.mix(1.4, (crank, 0, -4), (B.dec(B.pitch(B.S("anvil", rng, k=v), 0.6), 0.1), 0, -2),
                             (growl, 0.03, 0), (howl, 0.05, -6), (steam, 0.25, -6),
                             (B.dec(B.pitch(B.S("anvil", rng, k=v + 1), 0.55), 0.1), 0.25, -6),
                             (B.lp(B.rattle(0.8, rng, 25, 1.4, 2.4), 6000), 0.3, -12),
                             (B.pitch(B.S("bd", rng, k=v), 0.7), 0, -4)), 11000), 0.4, 0.08)


def r_intro(rng, v):
    """The reveal hit: a horn + trombone + tuba chord stab on timpani and gong, the siren falling away under it."""
    stab = [(B.dec(vnote("Brass/F Horn/stac", m, k=v), 0.35), 0.0, g) for m, g in ((50, -2), (53, -4), (57, -5))]
    stab += [(B.dec(vnote("Brass/Tenor Trombone/stac", 38, k=v), 0.4), 0.0, -2),
             (B.dec(vnote("Brass/Tuba/stac", 26, k=v), 0.5), 0.0, -3)]
    return B.verb(B.mix(1.5, (B.pitch(B.S("timp", rng, k=v), 0.7), 0, 0), (B.pitch(B.S("bd", rng, k=v), 0.6), 0, -2),
                        (B.cut(B.pitch(B.S("gong", rng, k=v), 0.55), 1.4), 0.005, -7),
                        (B.cut(B.S("crash", rng, k=v), 1.2), 0.005, -11), *stab,
                        (siren(rng, v, 0.9, 0.45, 1.3), 0.05, -12), (fightbell(rng, v, 1.0, 0.5), 0, -10)), 0.55, 0.12)


def r_ult(rng, v):
    """Winding up: the ratchet cranking faster, bowed steel and the siren climbing, steam building, a lock clank."""
    L = 1.5
    hit = 1.22
    crank = B.glide(B.S("ratchet", rng, k=v), 0.7, 2.0)[: int(hit * SR)]
    crank = crank * np.linspace(0.4, 1, len(crank))
    steel = B.cut(B.glide(B.S("brake_bow", rng, k=v), 0.7, 1.6), hit, 0.05)
    rise = siren(rng, v + 2, 0.6, 1.25, hit)
    build = B.hiss(hit, rng, hit * 0.9, 0.2, 2000, 10000)
    return B.verb(B.mix(L, (crank, 0, -2), (steel * np.linspace(0.2, 1, len(steel)), 0, -8),
                        (rise * np.linspace(0.2, 1, len(rise)) ** 1.5, 0, -8), (build, 0, -12),
                        (clunk(rng, v, 1.2), hit, 0), (B.dec(B.pitch(B.S("anvil", rng, k=v), 1.1), 0.12), hit, -4)),
                  0.4, 0.08)


def r_sudden(rng, v):
    """The clock strikes: two heavy tower-bell tolls on a brake drum, a low tuba, a heartbeat drum, the siren sinking."""
    toll = B.cut(B.note("chimes", 52 + v), 1.3, 0.5)
    tuba = B.dec(vnote("Brass/Tuba/stac", 28, k=v), 0.5)
    beat = B.lp(B.pitch(B.S("bd", rng, k=v), 0.75), 400)
    gong = B.cut(B.pitch(B.S("gong", rng, k=v), 0.7), 1.2, 0.5)
    chain = B.lp(B.rattle(0.9, rng, 30, 0.9, 1.6), 5000)
    return B.verb(B.mix(1.5, (toll, 0, -7), (fightbell(rng, v, 0.8, 0.35), 0, -3), (gong, 0.0, -6), (toll, 0.48, -8), (B.cut(B.pitch(B.S("crash", rng, k=v), 0.6), 1.2), 0.0, -9),
                        (fightbell(rng, v + 1, 0.75, 0.35), 0.48, -3), (gong, 0.48, -8), (tuba, 0.0, -4),
                        (beat, 0.0, -2), (beat, 0.2, -6), (beat, 0.48, -2), (beat, 0.68, -6), (chain, 0.05, -7),
                        (siren(rng, v, 0.8, 0.45, 1.3), 0.15, -12)), 0.6, 0.14)


def r_overheat(rng, v):
    """Boiler blowing: a steam-whistle shriek (the toy train whistle, pushed up), a hiss jet, hot metal pinging."""
    whistle = B.cut(B.pitch(B.S("train_sus", rng, k=v), 1.35), 0.7, 0.3)
    jet = B.hiss(1.2, rng, 0.01, 0.4, 2500, 11000)
    pings = [(B.dec(B.pitch(B.S("anvil", rng, k=v + i), rng.uniform(2.0, 2.8)), 0.08), 0.35 + 0.17 * i + rng.uniform(0, 0.05), -10 - 2 * i)
             for i in range(4)]
    return B.verb(B.mix(1.3, (whistle, 0, -2), (jet, 0.02, -3), *pings, (B.rattle(0.7, rng, 25, 2.0, 3.0), 0.3, -14),
                        (B.dec(B.pitch(B.S("brake", rng, k=v), 0.9), 0.2), 0, -8)), 0.35, 0.08)


# ---------------------------------------------------------------- calls and goes
def r_rematch(rng, v):
    """I'm in again: a ticket punched (slapstick + claves) and a small hand bell tick."""
    return B.verb(B.mix(0.45, (B.pitch(B.S("slap", rng, k=v), 1.3), 0, 0), (B.pitch(B.S("claves", rng, k=v), 1.1), 0.0, -5),
                        (B.lp(B.pitch(B.S("bd", rng, k=v), 1.8), 700), 0, -9),
                        (B.cut(B.pitch(B.S("hbell", rng, k=v), 1.3 + 0.1 * v), 0.35), 0.07, -6)), 0.3, 0.08)


def r_mergego(rng, v):
    """A heavy lever pulled: the ratchet catches, ka-CHUNK, a steam puff and a short trombone blat."""
    tick = B.cut(B.pitch(B.S("ratchet_fast", rng, k=v), 1.1), 0.12, 0.3)
    blat = B.dec(W.SV(W.TBN + "Short", "Trombone_Short_*.wav", k=v + 3), 0.18)
    return B.verb(B.mix(0.8, (tick, 0, -5), (clunk(rng, v, 0.75), 0.1, 0), (B.pitch(B.S("timp", rng, k=v), 0.9), 0.1, -5),
                        (B.sat(blat, 1.6), 0.12, -5), (B.hiss(0.35, rng, 0.01, 0.12), 0.14, -12)), 0.35, 0.08)


def r_disaster(rng, v):
    """News-flash hit: a trumpet chord stab on timpani + crash, then the alarm bell (brake drum) rattled."""
    stab = [(B.dec(vnote("Brass/Trumpet/stac", m, k=v), 0.25), 0, g) for m, g in ((65, -1), (68, -3), (72, -4))]
    roll = [(fightbell(rng, v + i, 1.45, 0.12), 0.22 + 0.065 * i, -10 - 0.6 * i) for i in range(9)]
    return B.verb(B.mix(1.2, (B.pitch(B.S("timp", rng, k=v), 0.85), 0, 0), (B.pitch(B.S("bd", rng, k=v), 0.8), 0, -3),
                        (B.cut(B.S("crash", rng, k=v), 1.0), 0.003, -8), *stab, *roll), 0.45, 0.1)


# ---------------------------------------------------------------- successes and buys
def r_dodge(rng, v):
    """Swish-tink: a short air swish past the ear and a bright agogo / finger-cymbal tink (take + pitch vary)."""
    sw = W.air(0.13, 900, 5500, rng, 0.55, 0.6, 0.5, 9000)
    tink = B.dec(B.pitch(B.S("agogo", rng, k=v), [2.0, 2.12, 1.89, 2.24][v % 4]), 0.05)
    glint = B.dec(B.pitch(B.S("fingc", rng, k=0), [1.5, 1.6, 1.42, 1.68][v % 4]), 0.07)
    return B.mix(0.25, (sw, 0, -4), (tink, 0.045, 0), (glint, 0.047, -9),
                 (B.scuff(0.01, rng, 3000, 12000, 0.002), 0.045, -10))


def r_shop(rng, v):
    """Cash register: the drawer crank, the register bell, coins in the tray, the drawer slam, a carnival bell on top."""
    crank = B.cut(B.pitch(B.S("ratchet_fast", rng, k=v), 1.4), 0.16, 0.3)
    ding = B.cut(px("bell_ding"), 0.6, 0.5)
    coins = B.cut(B.pitch(B.S("sleigh", rng, k=v), 1.5), 0.3, 0.6)
    slam = B.mix(0.3, (B.lp(B.pitch(B.S("wood", rng, k=v), 0.5), 2500), 0, 0), (B.lp(B.pitch(B.S("bd", rng, k=v), 1.5), 600), 0, -5))
    carn = B.cut(B.pitch(B.S("hbell", rng, k=v), 1.0 + 0.12 * v), 0.6, 0.5)
    return B.verb(B.mix(0.9, (crank, 0, -5), (ding, 0.13, 0), (slam, 0.15, -4), (coins, 0.17, -9), (carn, 0.2, -8)), 0.3, 0.08)


def r_queue(rng, v):
    """A turnstile: ratchet click, the arm's wood knock, a small cowbell tick."""
    click = B.cut(B.pitch(B.S("ratchet_fast", rng, k=v), 0.9), 0.05, 0.4)
    return B.verb(B.mix(0.4, (click, 0, -4), (B.lp(B.pitch(B.S("wood", rng, k=v + 2), 0.7), 3500), 0.06, 0),
                        (B.lp(B.pitch(B.S("bd", rng, k=v), 1.6), 600), 0.06, -8),
                        (B.dec(B.pitch(B.S("cowbell", rng, k=v), 1.25 + 0.08 * v), 0.06), 0.07, -9)), 0.25, 0.06)


def r_goals(rng, v):
    """A ticket stamp (rubber stamp thud + paper) and a small trumpet fanfare, 3 notes up."""
    paper = B.hp(rng.standard_normal(int(0.05 * SR)), 2500) * np.exp(-B.t(0.05) / 0.012)
    stamp = B.mix(0.3, (B.pitch(B.S("slap", rng, k=v), 0.85), 0, -2), (B.lp(B.pitch(B.S("bd", rng, k=v), 1.2), 500), 0, 0),
                  (paper, 0.002, -10))
    fan = [(B.dec(vnote("Brass/Trumpet/stac", m, k=i), 0.22 if i < 2 else 0.45), 0.2 + 0.1 * i, -1 - (i < 2) * 2)
           for i, m in enumerate((67, 71, 74))]
    return B.verb(B.mix(1.2, (stamp, 0, 0), *fan, (B.cut(B.S("tri", rng, k=v), 0.6), 0.4, -16)), 0.4, 0.1)


def r_badge(rng, v):
    """A brass medal clanked on: anvil + finger cymbal + cowbell, a horn note, then a small crowd cheering."""
    clank = B.mix(0.6, (B.dec(B.pitch(B.S("anvil", rng, k=v), 1.6), 0.15), 0, 0),
                  (B.dec(B.pitch(B.S("fingc", rng, k=0), 1.1), 0.5), 0.003, -6),
                  (B.dec(B.pitch(B.S("cowbell", rng, k=v), 0.9), 0.1), 0, -6))
    horn = B.dec(vnote("Brass/F Horn/stac", 55, k=v), 0.35)
    horn2 = B.dec(vnote("Brass/F Horn/stac", 62, k=v + 1), 0.35)
    return B.verb(B.mix(1.5, (clank, 0, 0), (horn, 0.1, -5), (horn2, 0.1, -8), (applause(1.3, rng), 0.15, -3)), 0.45, 0.1)


# ---------------------------------------------------------------- the laser
def servo(sec, f0, f1, rng):
    """A motor whine: a harmonic buzz gliding f0 -> f1 (the energy), roughened by a slowed real ratchet (the gears)."""
    hum = W.buzz(sec, f0, f1, rng, 0.01, 14)
    hum = B.bp(hum, 150, 5000)
    gears = B.glide(B.S("ratchet_fast", rng, k=0), 0.5, 1.2)[: int(sec * SR)]
    gears = np.pad(gears, (0, max(0, int(sec * SR) - len(gears))))
    return B.mix(sec, (hum, 0, -6), (B.lp(gears, 5000), 0, 0))


def r_lcharge(rng, v):
    """Eye cannon spooling: servo whine climbing, bowed steel climbing, sparks thickening, a click at full."""
    L = 1.1
    u = B.t(L) / L
    steel = B.cut(B.glide(B.S("brake_bow", rng, k=v), 0.8, 1.9), L, 0.08)
    return B.verb(B.mix(L, (servo(L, 90, 340, rng) * (0.3 + 0.7 * u), 0, -4), (steel, 0, -4),
                        (B.crackle(L, rng, 70, 3.0), 0, -6), (B.hiss(L, rng, L * 0.9, 0.1, 3000, 12000), 0, -14),
                        (B.dec(B.pitch(B.S("anvil", rng, k=v), 2.2), 0.04), L - 0.08, -10)), 0.35, 0.08)


def r_lbeam(rng, v):
    """A steady angry beam, a 2.0 s seamless loop: a bowed-steel drone, a buzzing hum wavering, sizzle, low rumble.
    Built 0.6 s long: the first 0.3 s dropped (start-up), the last 0.3 s crossfaded (equal power) into the head."""
    L, X = 2.0, 0.3
    n, nx = int(L * SR), int(X * SR)
    tot = n + 2 * nx  # one overlap thrown away at the head (filter / envelope start-up), one crossfaded
    T = tot / SR
    drone = B.S("brake_bow", rng, k=v)
    i0 = int(np.argmax(B.envelope(drone, 10))) * int(0.01 * SR)
    drone = drone[i0:]
    while len(drone) < tot * 1.4:
        drone = np.concatenate([drone, drone[::-1]])
    d1 = B.pitch(drone[: int(tot * 1.25)], 1.25)[:tot]
    d2 = B.pitch(drone[::-1][: int(tot * 1.34)], 1.335)[:tot]
    d1, d2 = (np.pad(d, (0, tot - len(d))) for d in (d1, d2))
    hum = B.sat(W.buzz(T, 110, 110, rng, 0.08, 20), 2.0)
    hum = np.pad(hum, (0, max(0, tot - len(hum))))[:tot]
    flick = 0.55 + 0.45 * B.smooth(tot, 45, rng)  # the beam's flicker (plasma, not a steady tone)
    plasma = B.bp(rng.standard_normal(tot), 500, 3500) * flick
    rumble = B.lp(rng.standard_normal(tot), 120, 4)
    y = B.mix(T, (B.bp(d1, 200, 9000), 0, -2), (B.bp(d2, 200, 9000), 0, -5), (B.bp(hum, 100, 6000) * flick, 0, -12),
              (plasma, 0, -3), (B.crackle(T, rng, 160), 0, -3),
              (B.hp(rng.standard_normal(tot), 4000) * (0.7 + 0.3 * B.smooth(tot, 10, rng)), 0, -14), (rumble, 0, -5))
    y = B.sat(y / (np.abs(y).max() + 1e-12), 1.6)
    y = np.pad(y, (0, max(0, tot - len(y))))[:tot][nx:]
    w = np.linspace(0, np.pi / 2, nx)
    head = y[:nx] * np.sin(w) + y[n:] * np.cos(w)
    return np.concatenate([head, y[nx:n]])


def r_lend(rng, v):
    """Power-down: the steel whine dropping, a steam sigh, a cooling clank, sparks dying."""
    L = 0.7
    steel = B.cut(B.glide(B.S("brake_bow", rng, k=v), 1.5, 0.6), 0.55, 0.5)
    return B.verb(B.mix(L, (steel, 0, -3), (servo(0.5, 300, 70, rng) * np.linspace(1, 0, int(0.5 * SR)), 0, -6),
                        (B.hiss(0.5, rng, 0.01, 0.2), 0.05, -8), (B.dec(B.pitch(B.S("anvil", rng, k=v), 1.3), 0.07), 0.0, -6),
                        (B.lp(B.pitch(B.S("wood", rng, k=v), 0.5), 2500), 0.0, -8),
                        (B.crackle(0.5, rng, 60, -0.8), 0.02, -10)), 0.3, 0.07)


# ---------------------------------------------------------------- the UI layer
def r_tap(rng, v):
    """A soft toy switch: press (a short high wood tick) + the release a hair later, a noise snap, all tiny."""
    r = [1.9, 2.15, 1.75][v % 3]
    press = B.dec(B.hp(B.pitch(B.S("claves", rng, k=v), r), 600), 0.01)
    rel = B.dec(B.hp(B.pitch(B.S("wood", rng, k=v + 1), r * 1.15), 900), 0.008)
    return B.mix(0.1, (press, 0, 0), (B.scuff(0.008, rng, 2500, 9000, 0.002), 0, -9), (rel, 0.028 + 0.004 * v, -9),
                 (B.lp(B.pitch(B.S("bd", rng, k=v), 3.0), 900), 0, -16))


def r_back(rng, v):
    """The same switch lower and duller: a wood thunk, a softer snap."""
    r = [1.1, 1.0][v % 2]
    return B.mix(0.16, (B.dec(B.lp(B.pitch(B.S("wood", rng, k=v + 3), r), 3500), 0.02), 0, 0),
                 (B.dec(B.hp(B.pitch(B.S("claves", rng, k=v), 1.3), 400), 0.008), 0, -10),
                 (B.lp(B.pitch(B.S("bd", rng, k=v), 2.2), 600), 0, -10))


def r_tab(rng, v):
    """A card flick: a short paper fwip into a small click."""
    n = int(0.06 * SR)
    fw = W.air(0.06, 1500, 6000, rng, 0.8, 0.3, 0.5, 10000)
    flick = B.hp(rng.standard_normal(n), 2000) * np.exp(-np.arange(n) / SR / 0.01)
    return B.mix(0.16, (fw, 0, -6), (flick, 0.045, -6), (B.dec(B.hp(B.pitch(B.S("claves", rng, k=v + 1), 2.4 + 0.2 * v), 800), 0.008), 0.05, 0))


def r_equip(rng, v):
    """A clip-on snap: a latch clicking shut (two metal clicks), a finger-cymbal glint, a palm slap."""
    c1 = B.dec(B.hp(B.pitch(B.S("anvil", rng, k=v), 3.2), 1500), 0.008)
    c2 = B.dec(B.hp(B.pitch(B.S("cowbell", rng, k=v), 2.6), 1500), 0.01)
    glint = B.dec(B.pitch(B.S("fingc", rng, k=0), 1.8 + 0.1 * v), 0.08)
    return B.verb(B.mix(0.3, (c1, 0, -2), (c2, 0.035, 0), (B.pitch(B.S("claps", rng, k=v), 1.5), 0.035, -8),
                        (glint, 0.04, -12)), 0.2, 0.05)


# ---------------------------------------------------------------- the catalogue
# name, recipe, variants, max seconds, LUFS-M target, family, the moment, what replaces in the game
K = [
    ("phase_change", r_phase, 1, 1.4, -12, "alarm", "boss phase 1>2, 2>3", "Siren (BossPhase)"),
    ("enrage", r_enrage, 1, 1.4, -12, "alarm", "boss enrage", "Siren (BossEnrage)"),
    ("boss_intro_sting", r_intro, 1, 1.5, -11, "alarm", "boss intro title card", "Siren (BossIntro)"),
    ("ultimate_charge", r_ult, 1, 1.5, -13, "alarm", "boss ultimate wind-up", "Siren (BossUltimate)"),
    ("sudden_death", r_sudden, 1, 1.5, -12, "alarm", "sudden death starts", "Siren (SuddenDeath)"),
    ("overheat", r_overheat, 1, 1.3, -14, "alarm", "boss overheat / stunned", "Siren (BossOverheat)"),
    ("rematch_vote", r_rematch, 1, 0.45, -19, "call", "rematch vote press", "Go"),
    ("merge_go", r_mergego, 1, 0.8, -16, "call", "MERGE button press", "Go"),
    ("disaster_call_hit", r_disaster, 1, 1.2, -12, "call", "disaster announce", "Go"),
    ("dodge_success", r_dodge, 4, 0.25, -19, "success", "dodging a boss attack", "OrbPick"),
    ("shop_buy", r_shop, 2, 0.9, -17, "success", "shop purchase confirm", "OrbPick"),
    ("queue_join", r_queue, 2, 0.4, -19, "success", "joining the boss queue", "OrbPick"),
    ("goals_claim", r_goals, 1, 1.2, -17, "success", "goals / quests claim", "(silent)"),
    ("badge_award", r_badge, 1, 1.5, -16, "success", "badge award toast", "(silent)"),
    ("laser_charge", r_lcharge, 1, 1.1, -15, "laser", "boss laser charge", "Crackle"),
    ("laser_beam_loop", r_lbeam, 1, 2.0, -16, "laser", "while the beam is on (Looped = true)", "Lightning"),
    ("laser_end", r_lend, 1, 0.7, -16, "laser", "beam stops", "(none)"),
    ("ui_tap", r_tap, 3, 0.12, -23, "ui", "default press sound for every button (UiPress)", "UiTick (per handler)"),
    ("ui_back", r_back, 2, 0.18, -22, "ui", "back / close", "UiBack"),
    ("ui_tab_switch", r_tab, 2, 0.18, -22, "ui", "tab switch", "UiTick"),
    ("ui_equip", r_equip, 2, 0.3, -20, "ui", "locker equip", "Pop / UiTick"),
]


def finish_loop(y, target):
    """A loop keeps its ends (no trim, no fade): hp 30 Hz, then gain to the target, limited under -1 dBFS."""
    y = B.hp(np.asarray(y, np.float64), 30)
    y = y / (np.abs(y).max() + 1e-12) * B.db(-6)
    m = B._meter()
    z = y
    g = target - B.lufs_m_max(y, m)
    for _ in range(6):
        z = y * B.db(g)
        if np.abs(z).max() > B.db(-1.2):
            z = B.limit(z)
        err = target - B.lufs_m_max(np.tile(z, 2), m)
        if abs(err) < 0.2:
            break
        g += err
    return z.astype(np.float32)


def lead_ms(y):
    a = np.abs(y)
    return float(np.argmax(a > a.max() * B.db(-40)) / SR * 1000)


def main(only):
    OUT.mkdir(parents=True, exist_ok=True)
    ip = OUT / "info.json"
    info = json.loads(ip.read_text()) if ip.exists() and only else {}
    audio = {}
    for name, fn, nv, mx, target, fam, moment, replaces in K:
        if only and name not in only:
            continue
        B.USED.clear()
        rows = []
        for v in range(nv):
            rng = np.random.default_rng(6000 + 31 * v + sum(map(ord, name)))
            raw = fn(rng, v)
            if name == "laser_beam_loop":
                y = finish_loop(raw, target)
            else:
                y = B.finish(fit(raw, mx), target, 6.0)
                if len(y) / SR > mx:
                    y = fit(y.astype(np.float64), mx).astype(np.float32)
            if np.abs(y).max() > B.db(-1.5):
                y = B.limit(y.astype(np.float64)).astype(np.float32)
            f = f"{name}_{v + 1}.ogg"
            write_audio(y[None], OUT / f)
            m = B.measure(y.astype(np.float64), 300)
            sp, _ = SP.check(y.astype(np.float64))
            rows.append({"file": f, "seconds": round(len(y) / SR, 3), "peak_db": m["peak_db"],
                         "lufs_m_max": m["lufs_m_max"], "lead_ms": round(lead_ms(y), 1), "clipped": bool(np.abs(y).max() >= 0.999),
                         "first": m["first"], "last": m["last"], "tail_db": m["tail_db"], "top_hz": m["top_hz"],
                         "purity": m["purity"], "centroid_hz": m["centroid_hz"], "spec_line": sp["line"],
                         "spec_flut": sp["flut"], "spec_pitch_st_per_s": sp["pitch"]})
            audio[f] = y.astype(np.float64)
        info[name] = {"moment": moment, "replaces": replaces, "family": fam, "max_seconds": mx, "lufs_m_target": target,
                      "doc": (fn.__doc__ or "").strip().replace("\n    ", " "), "variants": rows,
                      "sources": sorted(B.USED), "licence": LICENCE}
        print(name, [(r["seconds"], r["lufs_m_max"], r["peak_db"], r["lead_ms"], r["spec_line"]) for r in rows], flush=True)
    ip.write_text(json.dumps(info, indent=1))
    return info


if __name__ == "__main__":
    main(sys.argv[1:])
