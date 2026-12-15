"""Boss Your Friends sound effects v2: the redo after the user's first listen of v1 (2026-12-14).

Reuses v1's props, DSP, levelling and checks (tools/byf_sfx.py) and replaces the recipes of every key the user marked
for a redo. Kept keys are copied byte for byte from v1. Same key names and file contract as v1, so the game needs no
wiring change. The user's words per section are in REDO below and on the listening page.

New CC0 props (VSCO 2 Community Edition, Versilian Studios, CC0 1.0, local copy instruments/VSCO-2-CE): a 1950s tenor
trombone (falls, for the womp womp), tumba hits (the meat of a punch), log drums (wooden UI), suspended-cymbal crescendos
(the merge build). Plus VCSL's cajon.

Output: listening/boss-your-friends-sfx-v2/<Key>_<n>.ogg (all 43 keys) + info.json + notes.md + index.html.
Usage: python tools/byf_sfx_v2.py [key ...]   (no keys = all redone keys + copy the kept ones)
"""
import json
import shutil
import sys
from glob import glob
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import byf_sfx as B  # noqa: E402

SR = B.SR
V1 = B.OUT  # the previous version (kept keys are copied from here)
PREV, THIS = "v1", "v2"
LICENCE = ("VCSL + VSCO 2 CE samples: CC0 1.0 (Versilian Studios); synthesis + arrangement: "
           "original (mouthmixer tools/byf_sfx_v2.py)")
OUT = B.ROOT / "listening" / "boss-your-friends-sfx-v2"
VS = B.V.parent / "VSCO-2-CE"
PERC = "Percussion"
TBN = "Brass/OldTrombone/"
B.LIB["cajon"] = (B.ST + "Cajon", "Cajon_hit1_*f*.wav")


def SV(folder, pat, rng=None, k=None):
    """A take from VSCO 2 CE (round-robin k or random)."""
    fs = sorted(glob(str(VS / folder / pat)))
    if not fs:
        raise FileNotFoundError(f"{folder}/{pat}")
    f = fs[k % len(fs)] if k is not None else fs[rng.integers(len(fs))]
    B.USED.add("VSCO-2-CE/" + str(Path(f).relative_to(VS)).replace("\\", "/"))
    return B.load(f).copy()


# ---------------------------------------------------------------- new shaped sounds
def air(sec, c0, c1, rng, peak=0.5, back=0.7, sigma=0.6, top=6000, env=None, fade=True):
    """A smooth woosh: noise through 1/3-octave bands weighted by a gaussian round a centre moving c0 -> c1 (by
    `peak`) and back; a sine-shaped swell; NO cloth flutter (v1's flutter read as scratchy) and a soft top."""
    n = int(sec * SR)
    u = np.arange(n) / n
    l0, l1 = np.log2(c0), np.log2(c1)
    c = np.where(u < peak, l0 + (l1 - l0) * (u / peak), l1 - (l1 - l0) * back * (u - peak) / (1 - peak + 1e-9))
    noise = rng.standard_normal(n)
    x = np.zeros(n)
    for k in range(32):
        fc = 70 * 2 ** (k / 3)
        if fc > top * 1.2:
            break
        x += B.bp(noise, fc * 2 ** (-1 / 6), fc * 2 ** (1 / 6)) * np.exp(-((np.log2(fc) - c) ** 2) / (2 * sigma ** 2))
    e = env(u) if env else np.where(u < peak, np.sin(np.pi / 2 * u / peak) ** 2,
                                    np.clip(np.cos(np.pi / 2 * (u - peak) / (1 - peak + 1e-9)), 0, None) ** 1.5)
    if env is not None and fade:  # a custom envelope still dies to silence (no cut tail)
        e = e * np.clip((1 - u) / 0.12, 0, 1) ** 2
    return B.lp(x * e, top)


def thump(f0, f1, tau, sec=0.4, gt=0.03):
    """The low body of a hit: a pitch-dropping sine (the weight under a real impact)."""
    tt = B.t(sec)
    f = f1 + (f0 - f1) * np.exp(-tt / gt)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / tau) * np.minimum(1, tt / 0.0015)


def leather(rng, sec=0.12, tau=0.01, lo=180, hi=2800):
    """A glove / body impact: a short low-mid noise slap (no high crackle, which read as sticks breaking)."""
    n = int(sec * SR)
    tt = np.arange(n) / SR
    return B.bp(rng.standard_normal(n), lo, hi) * np.exp(-tt / tau) * np.minimum(1, tt / 0.0008)


def soft(rng, sec=0.1, f=700, tau=0.018, att=0.002):
    """A rubber sole on the deck: a dull low thud with a 2 ms onset (v1's 0.6 ms heel + bright scuff was clappy)."""
    n = int(sec * SR)
    tt = np.arange(n) / SR
    return B.lp(rng.standard_normal(n), f, 4) * np.exp(-tt / tau) * np.minimum(1, tt / att)


def cloth(rng, sec=0.18):
    """A soft cloth rustle: low-mid noise, gentle swell (no fast flapping)."""
    n = int(sec * SR)
    u = np.arange(n) / n
    return B.bp(rng.standard_normal(n), 500, 2500) * np.sin(np.pi * u) ** 2 * (0.8 + 0.2 * B.smooth(n, 12, rng))


def buzz(sec, f0, f1, rng, jitter=0.02, nh=28):
    """Electric hum / arc: a jittery harmonic stack (mains-like buzz) gliding f0 -> f1."""
    n = int(sec * SR)
    tt = np.arange(n) / SR
    f = f0 * (f1 / f0) ** (tt / sec) * (1 + jitter * (B.smooth(n, 40, rng) - 0.5))
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.zeros(n)
    for k in range(1, nh + 1):
        if k * max(f0, f1) > 16000:
            break
        x += np.sin(k * ph + rng.uniform(0, 6.28)) / k
    return x


def wah(x, e, lo=380):
    """A plunger mute: crossfade from a dark (closed) to the open sound by e (0..1)."""
    e = np.asarray(e)[: len(x)]
    return B.lp(x, lo, 2) * (1 - e) + x * e


def cresc(sec, k):
    """The last `sec` seconds of a real suspended-cymbal crescendo, up to its peak."""
    x = SV(PERC, "susCymb1-cresc*", k=k)
    w = int(0.01 * SR)
    ip = int(np.argmax(B.envelope(x, 10))) * w
    seg = x[max(0, ip - int(sec * SR)): ip]
    seg = np.pad(seg, (int(sec * SR) - len(seg), 0))
    seg[: int(0.05 * SR)] *= np.linspace(0, 1, int(0.05 * SR))
    return seg


def pulse_siren(sec, rng, ratio, f_lo=130, f_hi=410, up=0.9, down=0.7):
    """An air-raid siren, modelled: two rotors chopping air (a soft pulse train with rich harmonics, not a whistle),
    wailing up from f_lo, holding, falling at the end; the chopped airflow noise rides on the same pulses."""
    n = int(sec * SR)
    tt = np.arange(n) / SR
    rise = np.clip(tt / up, 0, 1)
    fall = np.clip((tt - (sec - down)) / down, 0, 1)
    f = f_lo + (f_hi - f_lo) * (1 - (1 - rise) ** 2) * (1 - 0.7 * fall ** 1.5)
    f = f * (1 + 0.01 * (B.smooth(n, 3, rng) - 0.5))
    out = np.zeros(n)
    for r, g in ((1.0, 1.0), (ratio, 0.8)):
        ph = 2 * np.pi * np.cumsum(f * r) / SR
        p = np.exp(4 * (np.cos(ph) - 1))
        out += g * (p - p.mean()) + 0.35 * g * B.bp(rng.standard_normal(n), 300, 5000) * p
    return B.bp(out, 120, 3200) * np.minimum(1, tt / 0.15)


# ---------------------------------------------------------------- 1-2. punch combo, five takes
def punch2(rng, v, size):
    """A gloved fist on the rusty mech: the leather slap + a deep tumba skin (meat) + a cajon box thud + a low body
    thump + the plating as a dull clonk (brake drum pitched DOWN, low-passed). No claps, no slapstick, no plate grit:
    those read as sticks breaking. Bigger = lower, longer, more room; the finisher adds timpani + a low gong bloom."""
    L = [0.3, 0.38, 0.5, 0.95][size]
    r = rng.uniform(0.95, 1.05)
    body = B.dec(B.hp(B.lp(B.pitch(SV(PERC, "Tumba-HitN*", k=v), (0.8 - 0.06 * size) * r), 3200), 140), 0.05 + 0.02 * size)
    box = B.dec(B.lp(B.pitch(B.S("cajon", rng, k=v), (0.95 - 0.05 * size) * r), 4000), 0.06 + 0.02 * size)
    plate = B.dec(B.lp(B.pitch(B.S("brake", rng, k=v), (0.7 - 0.08 * size) * r), 3000), 0.04 + 0.03 * size)
    smack = B.dec(B.hp(B.pitch(SV(PERC, "Conga-HitN*", k=v), 1.0 * r), 250), 0.04)
    layers = [(leather(rng, 0.1, 0.018 + 0.004 * size, 250, 3500), 0, 0), (smack, 0, -2), (body, 0.001, -4), (box, 0, -2),
              (thump(130 - 10 * size, 50, 0.05 + 0.03 * size, L), 0.002, -11 + size), (plate, 0.002, -15 + 1.5 * size),
              (air(0.03, 3000, 6000, rng, 0.2, 1, 0.6, 9000), 0, -16)]
    if size >= 2:
        layers.append((B.lp(B.pitch(B.S("bd", rng, k=v), 0.8), 900), 0, -4))
    if size == 3:
        layers += [(B.pitch(B.S("timp", rng, k=v), 0.8), 0, -3),
                   (B.cut(B.lp(B.pitch(B.S("gong", rng, k=v), 0.55), 3000), 0.8), 0.01, -15),
                   (B.lp(B.rattle(0.4, rng, 25, 1.2, 2.0), 4500), 0.05, -19)]
    y = B.sat(B.mix(L, *layers), 1.05 + 0.1 * size)
    return B.verb(y, 0.25, 0.05 + 0.03 * size) if size >= 1 else y


def r_jab(rng, v):
    return punch2(rng, v, 0)


def r_cross(rng, v):
    return punch2(rng, v, 1)


def r_hook(rng, v):
    return punch2(rng, v, 2)


def r_finisher(rng, v):
    return punch2(rng, v, 3)


def r_swing(rng, v):
    """A fist through the air: a smooth low-mid woosh (centre ~250 -> 1.1 kHz and back) + a low 'vvm' body."""
    L = rng.uniform(0.22, 0.27)
    return B.mix(L, (air(L, 260, rng.uniform(900, 1300), rng, 0.45, 0.8, 0.7, 7000), 0, 0),
                 (air(L, 110, 280, rng, 0.45, 0.6, 0.5, 1200), 0, -7))


def r_footstep(rng, v):
    """Sneaker on the steel deck: a soft heel thud, the toe a beat later, a dull low deck note, barely any grit."""
    toe = rng.uniform(0.035, 0.055)
    return B.mix(0.24, (soft(rng, 0.1, rng.uniform(600, 800)), 0, 0), (thump(140, 70, 0.025, 0.15), 0, -8),
                 (soft(rng, 0.08, 900, 0.012), toe, -7),
                 (B.dec(B.lp(B.pitch(B.S("brake", rng, k=v), rng.uniform(0.6, 0.75)), 1500), 0.05), 0.001, -17),
                 (B.dec(B.bp(rng.standard_normal(int(0.05 * SR)), 1500, 4500), 0.012), toe, -24))


# ---------------------------------------------------------------- 3. moving
def r_jump(rng, v):
    """Push off: a soft sole thud + weight, a cloth rustle, a smooth rising air woosh (no metal tick, no flutter)."""
    return B.mix(0.36, (soft(rng, 0.1, 600, 0.015), 0, -5), (thump(120, 60, 0.03, 0.12), 0, -11),
                 (air(0.3, 220, rng.uniform(800, 1100), rng, 0.4, 0.5, 0.6, 7000), 0.01, 0), (cloth(rng, 0.18), 0, -14))


def r_doublejump(rng, v):
    """The air jump: an air puff then a flip, two quick swells ('whup-whup')."""
    puff = soft(rng, 0.12, 1500, 0.04, 0.003)
    a = rng.uniform(0.11, 0.14)
    return B.mix(0.44, (puff, 0, -4), (air(0.16, 300, 1200, rng, 0.5, 0.7, 0.6, 5000), 0.01, 0),
                 (air(0.2, 330, rng.uniform(1300, 1600), rng, 0.45, 0.8, 0.6, 7000), a, -1), (cloth(rng, 0.2), 0.02, -15))


def r_dash(rng, v):
    """A burst forward: an air puff and a big smooth pass-by woosh with a low body (no sneaker skid)."""
    L = rng.uniform(0.4, 0.46)
    return B.mix(L, (soft(rng, 0.1, 1200, 0.03, 0.002), 0, -6),
                 (air(L, 200, rng.uniform(1400, 1800), rng, 0.3, 0.85, 0.75, 8000), 0, 0),
                 (air(L, 90, 250, rng, 0.3, 0.6, 0.5, 1000), 0, -6))


def r_land(rng, v):
    """Feet on the deck: a soft double thud with weight, a dull deck clonk, cloth settling, a little dust."""
    tt = B.t(0.3)
    dust = B.lp(rng.standard_normal(len(tt)), 900) * np.exp(-tt / 0.1)
    return B.mix(0.42, (soft(rng, 0.14, 800, 0.025), 0, 0), (thump(110, 45, 0.06, 0.3), 0, -4),
                 (soft(rng, 0.1, 800, 0.015), rng.uniform(0.02, 0.035), -6),
                 (B.dec(B.lp(B.pitch(B.S("brake", rng, k=v), rng.uniform(0.55, 0.65)), 1500), 0.08), 0.002, -15),
                 (B.lp(B.pitch(B.S("bd", rng, k=v), 1.2), 500), 0.002, -9), (cloth(rng, 0.2), 0.01, -18), (dust, 0.01, -20))


# ---------------------------------------------------------------- 4. KO
def r_out(rng, v):
    """Your KO: a meaty whump, then you tumble away (a falling, spinning air woosh going distant), a far-off poof.
    No whistle at all (v1's toy-train whistle read as a train)."""
    L = 1.7
    spin = [5.5, 4.5, 6.5][v % 3]
    hit = B.mix(0.35, (leather(rng, 0.12, 0.012), 0, -2), (thump(120, 50, 0.07, 0.35), 0, 0),
                (B.lp(B.pitch(SV(PERC, "Tumba-HitN*", k=v), 0.58), 2500), 0, -3))
    n = int(1.15 * SR)
    tt = np.arange(n) / SR
    away = air(1.15, rng.uniform(1700, 2100), 260, rng, 0.97, 0, 0.7, 6000,
               env=lambda u: np.minimum(1, u / 0.04) * np.exp(-u * 2.4))
    away = away * (0.6 + 0.4 * np.sin(np.pi * spin * tt) ** 2)
    away = wah(away, 1 - tt / tt[-1], 900)
    tp = B.t(0.4)
    poof = B.verb(B.mix(0.6, (B.lp(rng.standard_normal(len(tp)), 700) * np.exp(-tp / 0.08) * np.minimum(1, tp / 0.01), 0, 0),
                        (B.lp(B.pitch(B.S("bd", rng, k=v), 1.2), 300), 0, -3)), 0.7, 0.35)
    return B.verb(B.mix(L, (hit, 0, 0), (away, 0.03, -3), (poof, 1.1, -17)), 0.4, 0.1)


# ---------------------------------------------------------------- 5. Scrapjaw
def r_crackle(rng, v):
    """The eye-laser charge: a menacing electric hum climbing and flickering, sparks thickening, bent steel groaning
    up, a sub rumble swelling; it peaks then lets go (the laser fires next)."""
    L, top = 1.25, 1.0
    tt = B.t(L)
    g = np.where(tt < top, (tt / top) ** 1.6, np.exp(-(tt - top) / 0.06))
    hum = B.sat(buzz(L, 48, [105, 95, 118][v % 3], rng, 0.05), 2.2)
    flick = B.lp(B.norm(np.abs(B.crackle(L, rng, 140, 4.0, 200, 4000))), 40, 1)
    hum = hum * (0.55 + 0.45 * B.norm(flick)) * g
    sparks = B.crackle(L, rng, 70, 6.0, 1500, 10000) * np.where(tt < top, 1, np.exp(-(tt - top) / 0.08))
    groan = B.cut(B.glide(B.S("brake_bow", rng, k=v), 0.45, 0.9), L, 0.2)
    groan = np.pad(groan, (0, max(0, len(tt) - len(groan))))[: len(tt)] * g
    rumble = B.lp(rng.standard_normal(len(tt)), 100, 4) * g
    return B.mix(L, (hum, 0, -3), (sparks, 0, -2), (groan, 0, -11), (rumble, 0, -5),
                 (B.hiss(L, rng, 0.9, 0.5, 2500, 10000) * g, 0, -15))


def r_laser(rng, v):
    """The eye laser / lightning: an air crack, a buzzing arc that flickers and dies, a burst of slinky spring zaps
    (the 'tzzap'), a dense sizzle, a low boom and a short rumble."""
    L = 1.1
    tt = B.t(L)
    crack = B.hp(rng.standard_normal(int(0.05 * SR)), 1500) * np.exp(-B.t(0.05) / 0.004)
    flick = B.lp((B.smooth(len(tt), 70, rng) > 0.45).astype(float), 250, 1)
    f0 = [120, 95, 140, 110][v % 4]
    arc = B.bp(B.sat(buzz(L, f0, f0 * 0.75, rng, 0.1), 4.0), 300, 9000) * np.exp(-tt / 0.32) * np.minimum(1, tt / 0.003) * (0.35 + 0.65 * flick)
    zl = []
    for i in range(4 + v % 3):
        z = B.zap(rng, 0.5, rng.uniform(0.55, 0.75), int(rng.integers(40, 75)), 2 + int(rng.integers(0, 3)), 0.02)
        zl.append((B.hp(B.sat(B.pitch(z, rng.uniform(0.8, 1.5)), 2.2), 700), rng.uniform(0, 0.32), -1 - 1.5 * i))
    zaps = B.mix(0.9, *zl)
    sizzle = B.crackle(L, rng, 300, -0.7, 2000, 14000) * np.exp(-tt / 0.35)
    thunder = B.lp(rng.standard_normal(len(tt)), 400) * np.exp(-tt / 0.4) * np.minimum(1, tt / 0.02)
    return B.verb(B.mix(L, (crack, 0, 0), (arc, 0, -5), (zaps, 0, -1), (sizzle, 0, 0),
                        (B.lp(B.pitch(B.S("bd", rng, k=v), 0.65), 350), 0, -10), (thunder, 0.01, -16)), 0.4, 0.12)


def r_siren(rng, v):
    """The disaster alarm: an air-raid siren (two rotors a tritone / semitone apart, modelled), wailing up out of a
    deep boom, a sub drone under it and bent steel groaning. Slow, low and dissonant: an alarm, not a whistle."""
    L = 2.7
    ratio = 2 ** ([6, 1, 6, 1][v % 4] / 12)
    s = pulse_siren(L - 0.05, rng, ratio, [130, 115, 145, 125][v % 4], [410, 370, 440, 395][v % 4])
    drone = B.lp(rng.standard_normal(int(L * SR)), 90, 4) * np.minimum(1, B.t(L) / 0.6)
    groan = B.cut(B.glide(B.S("brake_bow", rng, k=v), 0.42, 0.55), L, 0.4)
    hit = B.mix(1.4, (B.pitch(B.S("timp", rng, k=v), 0.55), 0, 0), (B.pitch(B.S("bd", rng, k=v), 0.6), 0, -2),
                (B.cut(B.lp(B.pitch(B.S("gong", rng, k=v), 0.45), 2500), 1.4), 0, -6))
    return B.verb(B.mix(L, (B.sat(s, 2.0), 0.05, 0), (drone, 0, -7), (groan, 0.1, -13), (hit, 0, -2)), 0.55, 0.15)


# ---------------------------------------------------------------- 6. merges: two epic energy sounds, variations
def surge(rng, v, hit, L):
    """ENERGY SURGE (in the spirit of v1's TIDAL-FALL): a real cymbal crescendo + a rising air roar + sparks + a sub
    swell build to the hit; then a deep bloom (timpani, drum, blast, low gong) and a long rushing wash out."""
    r = rng.uniform(0.92, 1.08)
    nb = int(hit * SR)
    ub = np.arange(nb) / nb
    build = air(hit, 250, 5000 * r, rng, 0.98, 0, 0.8, 12000, env=lambda u: u ** 2)
    sub = B.lp(rng.standard_normal(nb), 90, 4) * ub ** 2
    R = L - hit
    tr = B.t(R)
    wash = air(R, 4000 * r, 250, rng, 0.99, 0, 0.9, 12000, env=lambda u: np.minimum(1, u / 0.02) * np.exp(-u * 3.2))
    bloom = B.mix(R, (B.pitch(B.S("timp", rng, k=v), 0.7 * r), 0, 0), (B.pitch(B.S("bd", rng, k=v), 0.6 * r), 0, -1),
                  (B.boom(rng, 1.3, R), 0, -4), (B.cut(B.lp(B.pitch(B.S("gong", rng, k=v), 0.5 * r), 4000), R, 0.5), 0.01, -9),
                  (wash, 0, -2), (B.lp(rng.standard_normal(len(tr)), 80, 4) * np.exp(-tr / 0.6), 0, -2))
    y = B.mix(L, (build, 0, -5), (sub, 0, -9), (B.crackle(hit, rng, 60, 6.0, 2000, 11000), 0, -15),
              (cresc(hit, v), 0, -3), (bloom, hit, 0))
    return B.verb(B.sat(y, 1.2), 0.6, 0.15)


def vortex(rng, v, hit, L):
    """VORTEX BLAST (in the spirit of v1's BOMB-NADO): a howling wind vortex + a fizzing fuse + a cymbal swell build
    to the hit; then a big blast, a rushing wash and debris, the wind still spinning under it."""
    r = rng.uniform(0.92, 1.08)
    nb = int(hit * SR)
    fuse = B.crackle(hit, rng, 400, 0, 2500, 10000) * np.linspace(0.5, 1, nb)
    R = L - hit
    wash = air(R, 3500 * r, 220, rng, 0.99, 0, 0.9, 12000, env=lambda u: np.minimum(1, u / 0.02) * np.exp(-u * 2.8))
    tl = B.t(L)
    wind = B.wind(L, rng) * (0.5 + 0.5 * np.minimum(1, tl / hit)) * np.where(tl < hit, 1, np.exp(-(tl - hit) / 1.2))
    return B.verb(B.mix(L, (wind, 0, -4), (fuse, 0, -11), (cresc(hit, v + 1), 0, -5),
                        (B.boom(rng, 1.3, R), hit, 0), (wash, hit, -3),
                        (B.pitch(B.S("timp", rng, k=v), 0.65 * r), hit, -3)), 0.5, 0.12)


def r_merge(rng, v):
    return surge(rng, v, 0.45, 1.9)


def _move(kind):
    def f(rng, v):
        return (surge if kind == "surge" else vortex)(rng, v, 0.75, 2.6)
    f.__doc__ = kind
    return f


# ---------------------------------------------------------------- 7. menus, cards, pickups (no bells)
def log(rng, hi, k, r=1.0):
    return B.pitch(SV(PERC, f"LogDrum{'Hi' if hi else 'Lo'}_MedM*", k=k), r)


def r_uiopen(rng, v):
    """Open: a card fwip + two warm log-drum knocks going up (wood, not a bell)."""
    r = 1.7 * [1.0, 0.94, 1.06, 0.9][v % 4]
    return B.mix(0.34, (air(0.08, 800, 3500, rng, 0.7, 0.6, 0.6, 9000), 0, -11),
                 (B.dec(B.hp(B.pitch(B.S("wood", rng, k=v), 1.6), 400), 0.015), 0, -12),
                 (log(rng, False, v, r), 0.0, -2), (log(rng, True, v, r), 0.055, 0))


def r_uiback(rng, v):
    r = 1.7 * [1.0, 0.94, 1.06, 0.9][v % 4]
    return B.mix(0.32, (air(0.08, 3500, 800, rng, 0.25, 0.6, 0.6, 9000), 0, -12),
                 (log(rng, True, v, r), 0.0, -1), (log(rng, False, v, r), 0.055, -2))


def charge(rng, sec, f0, mult=4.0, top=10000):
    """An energy charge: a chorused harmonic buzz sweeping up as its filter opens, riding a rising air sweep."""
    tt = B.t(sec)
    u = tt / sec
    tone = sum(buzz(sec, f0 * d, f0 * mult * d, rng, 0.01, 18) for d in (1.0, 1.007, 0.994))
    tone = wah(tone, u ** 1.2, 600)
    sweep = air(sec, f0 * 2, f0 * mult * 6, rng, 0.95, 0.2, 0.6, top, env=lambda w: w ** 1.5, fade=False)
    return B.mix(sec, (tone * u ** 1.4, 0, -2), (sweep, 0, 0))


def r_orb(rng, v):
    """OrbPick: a quick energy charge-up that snaps into you (a soft low 'thup') with a fizz of sparks."""
    f0 = [150, 170, 135, 190][v % 4]
    c = 0.26
    tail = B.crackle(0.18, rng, 70, -0.8, 2500, 11000) * np.exp(-B.t(0.18) / 0.05)
    return B.verb(B.mix(0.5, (charge(rng, c, f0), 0, 0), (thump(190, 85, 0.04, 0.2), c - 0.01, -5),
                        (soft(rng, 0.08, 1500, 0.02), c - 0.01, -10), (tail, c, -14)), 0.3, 0.08)


def r_runnerding(rng, v):
    """The runner orb: a shorter, deeper energy pulse."""
    f0 = [100, 112, 90][v % 3]
    c = 0.15
    return B.verb(B.mix(0.36, (charge(rng, c, f0, 3.0, 7000), 0, 0), (thump(150, 70, 0.06, 0.25), c - 0.01, -3),
                        (B.crackle(0.12, rng, 60, -0.8, 2500, 10000) * np.exp(-B.t(0.12) / 0.04), c, -16)), 0.3, 0.08)


def r_buy(rng, v):
    """Purchase: the cash-drawer ratchet, then a coin bag landing on wood ('ka-chunk'), no bell."""
    coins = B.lp(B.rattle(0.22, rng, 140, 1.0, 1.5, tau=0.04), 4500)
    return B.verb(B.mix(0.6, (B.cut(B.pitch(B.S("ratchet_fast", rng, k=v), 1.6), 0.16), 0, -7),
                        (log(rng, False, v, [0.8, 0.85, 0.75][v % 3]), 0.15, 0), (coins, 0.15, -5),
                        (B.lp(B.pitch(B.S("bd", rng, k=v), 1.3), 400), 0.15, -9)), 0.3, 0.07)


# ---------------------------------------------------------------- 8. tester fail: womp womp
def r_testerfail(rng, v):
    """The puck drops back: a wood clunk, then a real trombone 'womp... wommmp' through a plunger (the second a fall
    a semitone down), in the tent."""
    pair = [("D2", "C#2"), ("E2", "D#2")][v % 2]
    a = SV(TBN + "Fall", f"Trombone_Fall_{pair[0]}_*.wav", k=0)[: int(0.36 * SR)]
    a = B.cut(a, 0.36, 0.3)
    b = SV(TBN + "Fall", f"Trombone_Fall_{pair[1]}_*.wav", k=v)
    ta, tb = B.t(len(a) / SR), B.t(len(b) / SR)
    ea = np.minimum(1, ta / 0.08) * (1 - 0.5 * np.clip((ta - 0.15) / 0.2, 0, 1))
    eb = np.minimum(1, tb / 0.1) * np.clip(1 - (tb - 0.25) / (tb[-1] - 0.25 + 1e-9), 0, 1) ** 0.7
    a, b = wah(a, ea), wah(b, eb)
    return B.verb(B.mix(0.05 + 0.44 + len(b) / SR + 0.1, (B.lp(B.pitch(B.S("wood", rng, k=v), 0.6), 3000), 0, -8),
                        (a, 0.05, 0), (b, 0.49, 0)), 0.45, 0.12)


# ---------------------------------------------------------------- what changed, per section (the user's words)
REDO = {  # key: (recipe, kind, what is in it now)
    "PunchSwing": (r_swing, "air", "smooth low-mid air woosh + a low body, no cloth flutter, soft top"),
    "PunchJab": (r_jab, "hit", "leather slap + conga smack + tumba skin (pitched down) + cajon + low thump + dull plate clonk"),
    "PunchCross": (r_cross, "hit", "jab, a bit lower and longer, a little room"),
    "PunchHook": (r_hook, "hit", "cross + bass drum, more room"),
    "PunchFinisher": (r_finisher, "hit", "hook + timpani + low gong bloom + a low scrap rattle"),
    "Footstep": (r_footstep, "hit", "soft rubber heel + toe thuds + low deck note, barely any grit"),
    "Jump": (r_jump, "air", "soft push-off thud + cloth rustle + smooth rising woosh"),
    "DoubleJump": (r_doublejump, "air", "air puff + a two-swell flip ('whup-whup')"),
    "Dash": (r_dash, "air", "air puff + big smooth pass-by woosh with a low body"),
    "Land": (r_land, "hit", "soft double thud + weight + dull deck clonk + cloth + dust"),
    "Out": (r_out, "air", "meaty whump + a spinning air woosh falling away + a far-off poof (no whistle)"),
    "Crackle": (r_crackle, "air", "climbing flickering electric hum + thickening sparks + rising steel groan + sub"),
    "Lightning": (r_laser, "air", "air crack + buzzing arc + a burst of spring zaps + dense sizzle + boom + rumble"),
    "Siren": (r_siren, "tonal", "modelled two-rotor air-raid siren (dissonant) + deep boom + sub drone + steel groan"),
    "Merge": (r_merge, "air", "ENERGY SURGE, short build: cymbal crescendo + air roar + sparks -> bloom + wash"),
    "MergeRockNado": (_move("vortex"), "air", "VORTEX BLAST: wind vortex + fuse + cymbal swell -> blast + wash"),
    "MergeBananaNado": (_move("vortex"), "air", "VORTEX BLAST (variations)"),
    "MergeBombNado": (_move("vortex"), "air", "VORTEX BLAST (variations)"),
    "MergeBananaFall": (_move("surge"), "air", "ENERGY SURGE: cymbal crescendo + air roar + sparks -> bloom + wash"),
    "MergeFrostFall": (_move("surge"), "air", "ENERGY SURGE (variations)"),
    "MergeTidalFall": (_move("surge"), "air", "ENERGY SURGE (variations)"),
    "UiOpen": (r_uiopen, "tonal", "card fwip + two log-drum knocks up (wood)"),
    "UiBack": (r_uiback, "tonal", "card fwip + two log-drum knocks down"),
    "OrbPick": (r_orb, "tonal", "energy charge-up (chorused buzz + rising air) + a soft thup + sparks"),
    "RunnerDing": (r_runnerding, "tonal", "a shorter, deeper energy pulse + thump"),
    "UiBuy": (r_buy, "tonal", "cash-drawer ratchet + coin bag on wood + drum"),
    "TesterFail": (r_testerfail, "tonal", "wood clunk + trombone 'womp... wommmp' through a plunger"),
}
HIT = {"Merge": 0.45, **{k: 0.75 for k in REDO if k.startswith("Merge") and k != "Merge"}}
B.LEAD_OK.update({k: h + 0.05 for k, h in HIT.items()})
SMOOTH = {"PunchSwing", "Jump", "DoubleJump", "Dash", "Out", "PunchJab", "PunchCross", "PunchHook", "PunchFinisher",
          "Land"}  # soft top on purpose (the user: scratchy / sticks breaking / skateboard on a desk)

SECTIONS = [  # (title, user's words, keys redone, keys kept, play list, question)
    ("1. Punch combo", "the swings are a bit too scratchy not like a woosh",
     [("PunchSwing", 1), ("PunchJab", 1), ("PunchSwing", 2), ("PunchCross", 1), ("PunchSwing", 3), ("PunchHook", 1),
      ("PunchSwing", 4), ("PunchFinisher", 1)], "Woosh now, not scratch? Punches meaty, not sticks?"),
    ("2. Five takes", "the punches sound a bit like sticks breaking, and the footsteps are a bit too clappy",
     [("PunchJab", i) for i in range(1, 6)] + [("Footstep", i) for i in range(1, 6)],
     "Punches: a fist, not breaking sticks? Footsteps: soft sneakers, not claps?"),
    ("3. Moving", "the jump and dash sounds like a toy skateboard on a desk",
     [("Jump", 1), ("Jump", 2), ("DoubleJump", 1), ("Dash", 1), ("Dash", 2), ("Land", 1)], "Body and air now, no little wheels?"),
    ("4. KO (Out only)", "all are good except the 'out' sounds more like a train whistle",
     [("Out", 1), ("Out", 2), ("Out", 3)], "Knocked out and flying off, no whistle?"),
    ("5. Scrapjaw: charge, laser, siren", "siren isnt scary and sounds like a slidewhistle, also the lightning is a bit "
     "too basic and should be more zappy, the crackle isnt very scary either",
     [("Crackle", 1), ("Lightning", 1), ("Crackle", 2), ("Lightning", 2), ("Siren", 1), ("Siren", 2)],
     "Charge scary? Laser zappy? Siren an alarm, not a slide whistle?"),
    ("6. Merges: two epic sounds, with variations", "the only decent ones are merge tidal fall and mergebombnado "
     "because they have an epic energy vibe about them ... just a few variations of 1 or 2 sound is fine",
     [("Merge", 1), ("MergeTidalFall", 1), ("MergeFrostFall", 2), ("MergeBombNado", 1), ("MergeRockNado", 2)],
     "Epic energy? (MERGE!, then Energy Surge x2, then Vortex Blast x2)"),
    ("7. Menus, cards, pickups", "a bit too 'christmas bell' like. the orb should also sound more like an energy "
     "charge type thing", [("UiOpen", 1), ("UiBack", 1), ("OrbPick", 1), ("OrbPick", 2), ("RunnerDing", 1), ("UiBuy", 1)],
     "No bells? Orb an energy charge?"),
    ("8. Strength tester: fail", "test fail sounds like a trainhorn ... a 'womp womp' ... would be funnier",
     [("TesterHit", 1), ("TesterRise", 1), ("TesterFail", 1), ("TesterFail", 2)], "Funny womp womp? (hit + rise are v1, kept)"),
]
SEC_OF = {}
for _t, _w, _items, _q in SECTIONS:
    for _k, _n in _items:
        SEC_OF.setdefault(_k, f"{_t}: user: {_w}")
for _k in REDO:
    SEC_OF.setdefault(_k, next(f"{t}: user: {w}" for t, w, _i, _q in SECTIONS if t[0] == ("6" if _k.startswith("Merge") else "7")))
KEPT_NOTE = {
    "UiTick": "section 2: no note on it", "PoundHit": "section 4: good", "SlamThud": "section 4: good",
    "Hurt": "section 4: good", "Knockdown": "section 4: good", "ReviveUp": "section 4: good",
    "Telegraph": "section 5: not named", "Stomp": "section 5: not named", "Quake": "section 5: not named",
    "Roar": "section 5: not named", "Pop": "section 7: no bell in it", "StickerPop": "section 7: no bell in it",
    "TesterHit": "section 8: good", "TesterRise": "section 8: good", "TesterBell": "section 8: good",
}


def main(only):
    OUT.mkdir(parents=True, exist_ok=True)
    v1 = json.loads((V1 / "info.json").read_text())
    ip = OUT / "info.json"
    info = json.loads(ip.read_text()) if ip.exists() and only else {}
    for idx, (key, slot, where, _fn, nvar, family, _kind, target, _layers) in enumerate(B.K):
        if key not in REDO:
            if not only:
                for r in v1[key]["variants"]:
                    shutil.copy2(V1 / r["file"], OUT / r["file"])
                info[key] = {**v1[key], THIS: f"kept: {PREV} file unchanged (" + KEPT_NOTE.get(key, "") + ")"}
            continue
        if only and key not in only:
            continue
        fn, kind, layers = REDO[key]
        B.USED.clear()
        allow = 2.0 if kind == "hit" else 5.0
        raws = [fn(np.random.default_rng(7000 + 1000 * idx + 17 * v), v) for v in range(nvar)]
        reach = [B.lufs_m_max(B.finish(r, target, allow)) for r in raws]
        eff = min(target, min(reach) + 0.3)
        rows, sigs = [], []
        for v in range(nvar):
            y = B.finish(raws[v], eff, allow)
            name = f"{key}_{v + 1}"
            B.write_audio(y[None], OUT / f"{name}.ogg")
            m = B.measure(y, 300 if family in ("punch", "big", "boss", "tester", "merge") else 150)
            fl = B.flags(m, kind, family, key, target)
            if key in SMOOTH:
                fl = [f for f in fl if not f.startswith("top")]
            m["flags"] = fl
            m["hf4k_share"] = hf_share(y)
            rows.append({"file": f"{name}.ogg", **m})
            sigs.append(y)
        pairs = [(i, j) for i in range(nvar) for j in range(i + 1, nvar)]
        corr = max((B.env_corr(sigs[i], sigs[j]) for i, j in pairs), default=0)
        bdiff = min((B.band_diff(sigs[i], sigs[j]) for i, j in pairs), default=99)
        distinct = all(B.env_corr(sigs[i], sigs[j]) < 0.97 or B.band_diff(sigs[i], sigs[j]) >= 1.0 for i, j in pairs)
        lv = [r["lufs_m_max"] for r in rows]
        info[key] = {"lufs_m_level": round(eff, 1), "slot": slot or "NEW", "new_slot": slot is None, "plays_on": where,
                     "family": family, "kind": kind, "lufs_m_target": target, "layers": layers, "variants": rows,
                     "variant_env_corr_max": round(corr, 3), "variant_band_diff_min_db": round(bdiff, 2),
                     "variants_distinct": distinct, "hit_at_s": HIT.get(key, 0.0),
                     "variant_lufs_spread": round(max(lv) - min(lv), 2), "sources": sorted(B.USED) or ["own synthesis"],
                     THIS: "REDONE: " + SEC_OF[key],
                     "licence": LICENCE}
        bad = [f"{r['file']}: {', '.join(r['flags'])}" for r in rows if r["flags"]]
        if max(lv) - min(lv) > 2.0:
            bad.append(f"variant loudness spread {max(lv) - min(lv):.1f} LU")
        v1m = v1[key]["variants"][0]
        print(f"{key:16s} {nvar} var LUFS-M {np.mean(lv):6.1f} corr {corr:.2f} bd {bdiff:.1f} | purity "
              f"{v1m['purity']:.2f}->{rows[0]['purity']:.2f} centroid {v1m['centroid_hz']}->{rows[0]['centroid_hz']} "
              f"hf4k {hf_share_file(V1 / v1m['file']):.2f}->{rows[0]['hf4k_share']:.2f} | "
              f"{'OK' if not bad and distinct else 'FLAGS: ' + ('' if distinct else 'SAME ') + ' | '.join(bad)}", flush=True)
    order = [k[0] for k in B.K]
    info = {k: info[k] for k in order if k in info}
    ip.write_text(json.dumps(info, indent=1, default=float))
    sheet(info)


def hf_share(y):
    from scipy.signal import welch
    f, p = welch(y, SR, nperseg=min(4096, len(y)))
    return round(float(p[f >= 4000].sum() / p.sum()), 3)


def hf_share_file(path):
    import soundfile as sf
    y, _ = sf.read(str(path))
    return hf_share(y if y.ndim == 1 else y.mean(axis=1))


def sheet(info):
    import html as H
    rows = []
    for title, words, items, q in SECTIONS:
        files = [f"{k}_{n}.ogg" for k, n in items if k in info]
        secs = sum(next(r["seconds"] for r in info[k]["variants"] if r["file"] == f"{k}_{n}.ogg") for k, n in items if k in info)
        names = ", ".join(f"{k} {n}" for k, n in items)
        rows.append(f"""<section><h2>{H.escape(title)}</h2><p class=w>You said: &ldquo;{H.escape(words)}&rdquo;</p>
<p class=m>{H.escape(names)} &middot; {secs:.0f} s</p>
<button onclick="playSeq({H.escape(json.dumps(files))}, this)">&#9654; play</button> <span class=q>{H.escape(q)}</span>
<label><input type=radio name="{H.escape(title)}" value=good> good</label>
<label><input type=radio name="{H.escape(title)}" value=redo> redo</label>
<input class=note placeholder="which one / what's wrong" data-t="{H.escape(title)}"></section>""")
    kept = ", ".join(f"{k} ({KEPT_NOTE[k]})" for k in KEPT_NOTE)
    page = f"""<!doctype html><meta charset=utf-8><title>BYF sound effects {THIS}: listening sheet</title>
<style>body{{font:15px system-ui;max-width:760px;margin:24px auto;padding:0 12px}}section{{border-top:1px solid #ccc;padding:8px 0}}
h2{{font-size:16px;margin:4px 0}}.m{{color:#666;font-size:12px;margin:2px 0}}.w{{color:#555;font-style:italic;margin:2px 0}}
.q{{margin:0 8px}}.note{{width:100%;margin-top:4px}}button{{font-size:15px}}</style>
<h1>Boss Your Friends: sound effects {THIS} (about 3 minutes)</h1>
<p>The redo from your notes on {PREV}. Only the redone sounds are here. Headphones, game volume. Press play on each block
in order; each sound plays once with a short gap. Mark good or redo, then press <b>copy my notes</b> and paste them to Claude.</p>
{''.join(rows)}
<section><h2>Kept from {PREV} (you marked them good, or did not name them)</h2><p class=m>{H.escape(kept)}</p></section>
<p><button onclick=copyNotes()>copy my notes</button> <span id=done></span></p>
<p class=m>All files (every key, kept ones included), their numbers and licences: info.json and notes.md in this folder.</p>
<script>
let busy=false;
async function playSeq(files, btn){{ if(busy) return; busy=true; btn.disabled=true;
 for(const f of files){{ const a=new Audio(f); await new Promise(r=>{{a.onended=r;a.onerror=r;a.play().catch(r);}});
  await new Promise(r=>setTimeout(r,450)); }} busy=false; btn.disabled=false; }}
function copyNotes(){{ const out=[]; document.querySelectorAll('section').forEach(s=>{{ const h=s.querySelector('h2').textContent;
 const c=s.querySelector('input[type=radio]:checked'); const n=s.querySelector('.note'); if(!n) return;
 out.push(h+': '+(c?c.value:'-')+(n.value?' ('+n.value+')':'')); }});
 navigator.clipboard.writeText('BYF SFX {THIS}\\n'+out.join('\\n')).then(()=>document.getElementById('done').textContent='copied'); }}
</script>"""
    (OUT / "index.html").write_text(page, encoding="utf-8")


if __name__ == "__main__":
    main(set(sys.argv[1:]))
