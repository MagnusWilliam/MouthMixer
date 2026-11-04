"""Candy Core (Roblox game 3): the sound effects for the v4 actions (HQ v7 audio gap audit, 2026-11-04). The game
plays Roblox stand-ins shared with Breakout (swoosh, victory, bass); these are Candy Core's own, in the music's world
(D major, hard xylophone, candy pops, pop-rock fizz, sugar-glass crunch, steel drum) and not shared with any other game.
- CatapultLaunch / CatapultLand: the spoon catapult's sprung "thwang" and whoosh up; a soft frosting squish on top.
- UmbrellaOpen / UmbrellaGlide (seamless loop) / UmbrellaLand: the cotton-candy umbrella's fwump, its airy float, the
  soft landing.
- RocketLaunch / RocketLand: the soda rocket out of the pit (fizz + rising whoosh); a bouncy thud by the jar.
- Hire: a kitchen service bell and a xylophone "ta-da" (D A D).
- CannonFire / PerfectShot: the candy cannon's hollow thoomp + fizz trail; the perfect shot's xylophone run + steel drum.
- GiantYum: the giant's bite (a deep crunch) and a low, happy "mmm" for the Taste Tester crit.
- LayerBreak: the pit floor giving way (crunch + drop thud, no tune: 05 New Layer carries the tune on top).
Every one-shot starts on its first sample, peaks at -1 to -6 dBFS (softer for the frequent ones) and never clips; 44.1
kHz stereo .ogg (+ preview/<name>.wav), names = the slot names in Candy Core's client/Sfx.luau.
Usage: python tools/candy_core_sfx.py [out folder]   (default listening/candy-core/sfx/)
"""
import html
import json
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cozy_music as C  # noqa: E402
from build_a_pet_audio import finish_shot, loudness  # noqa: E402
from candy_core_music import _bp, _place, chord, crunch, fizz, pop, shimmer  # noqa: E402
from goo_lab_music import hz  # noqa: E402

from mouthmixer.arrange.render import write_audio  # noqa: E402

SR = C.SR
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "listening" / "candy-core" / "sfx"


def _lp(x, f, order=2):
    from scipy.signal import butter, sosfilt
    return sosfilt(butter(order, f, "lowpass", fs=SR, output="sos"), x)


# ---- candy sounds: f(notes [(start s, length s, pitch, vel)], total s) -> (2, n)
def twang(ns, total):
    """A big sprung spoon: a metal "thwang" (a sine with two inharmonic partials) whose pitch wobbles fast and settles,
    like a ruler flicked on a table edge."""
    out = np.zeros((2, int(total * SR)), np.float32)
    for t, l, p, v in ns:
        n = int(l * SR)
        tt = np.arange(n) / SR
        f = hz(p) * (1 + 0.18 * np.exp(-tt / 0.08) * np.sin(2 * np.pi * 18 * tt))
        ph = 2 * np.pi * np.cumsum(f) / SR
        x = (np.sin(ph) + 0.35 * np.sin(2.76 * ph) * np.exp(-tt / 0.05) + 0.2 * np.sin(5.4 * ph) * np.exp(-tt / 0.02))
        _place(out, x * np.exp(-tt / (l * 0.35)) * np.minimum(1, tt / 0.0008), t, v, 0)
    return out


def whoosh(ns, total):
    """Air rushing past: noise whose bright spot sweeps 4 octaves up from 300 Hz (down when the pitch is under 60),
    swelling in and out, wide. The sweep crossfades smoothly across fixed half-octave bands."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(83)
    for t, l, p, v in ns:
        n = int(l * SR)
        tt = np.arange(n) / SR
        u = tt / l if p >= 60 else 1 - tt / l
        centre = 4 * u  # octaves above 300 Hz
        noise = rng.standard_normal(n)
        x = np.zeros(n)
        for k in range(10):  # bands at 300 Hz * 2^(k/2)
            lo = 300 * 2 ** (k / 2 - 0.25)
            band = _bp(noise, lo, min(lo * 2 ** 0.5, 18000))
            x += band * np.exp(-((k / 2 - centre) ** 2) / (2 * 0.5 ** 2))
        env = np.sin(np.pi * np.clip(tt / l, 0, 1)) ** 1.5
        x *= env
        out[:, int(t * SR):int(t * SR) + n] += np.stack([x, np.roll(x, 90)])[:, :out.shape[1] - int(t * SR)] * (v / 127)
    return out


def squish(ns, total):
    """A frosting squish: a soft low thump with a wet squelch (filtered noise with a quick falling band)."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(89)
    for t, l, p, v in ns:
        n = int(l * SR)
        tt = np.arange(n) / SR
        thump = np.sin(2 * np.pi * np.cumsum(hz(p) * (1 + 1.5 * np.exp(-tt / 0.02))) / SR) * np.exp(-tt / 0.07)
        sq = _lp(rng.standard_normal(n), 1800) * np.exp(-tt / 0.05) * (1 + np.sin(2 * np.pi * 35 * tt)) * 0.5
        _place(out, (thump + sq) * np.minimum(1, tt / 0.0008), t, v, 0)
    return out


def fwump(ns, total):
    """Fabric snapping open: a fast low-passed noise puff with a short low swell under it."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(97)
    for t, l, p, v in ns:
        n = int(l * SR)
        tt = np.arange(n) / SR
        puff = _lp(rng.standard_normal(n), 1200, 3) * np.exp(-tt / 0.04) * 2.2
        flap = _bp(rng.standard_normal(n), 1500, 5000) * np.exp(-tt / 0.012) * 0.6
        body = np.sin(2 * np.pi * np.cumsum(hz(p) * (1.6 - 0.6 * np.exp(-tt / 0.03))) / SR) * np.exp(-tt / 0.06) * 0.7
        _place(out, (puff + flap + body) * np.minimum(1, tt / 0.0006), t, v, 0)
    return out


def breeze(seconds, seed=101):
    """A soft airy float loop: two bands of noise slowly breathing at loop-locked rates, made seamless by a 0.4 s
    crossfade of the end into the start."""
    rng = np.random.default_rng(seed)
    xf = int(0.4 * SR)
    n = int(seconds * SR)
    tt = np.arange(n + xf) / SR
    lo = _bp(rng.standard_normal(n + xf), 250, 900) * (0.7 + 0.3 * np.sin(2 * np.pi * tt / seconds))
    hi = _bp(rng.standard_normal(n + xf), 2500, 7000) * (0.5 + 0.5 * np.sin(2 * np.pi * 2 * tt / seconds + 1)) * 0.25
    flut = 1 + 0.15 * np.sin(2 * np.pi * 7 / seconds * tt)  # the canopy fluttering a little
    x = (lo + hi) * flut
    y = np.stack([x, np.roll(x, 200)])
    head, tail = y[:, :xf], y[:, n:n + xf]
    w = np.linspace(0, 1, xf)
    loop = y[:, :n].copy()
    loop[:, :xf] = head * np.sqrt(w) + tail * np.sqrt(1 - w)
    return loop


def bell(ns, total):
    """A kitchen service bell ("ding!"): a bright FM bell with a long ring, struck with a small metal click."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(103)
    for t, l, p, v in ns:
        n = int(l * SR)
        tt = np.arange(n) / SR
        f = hz(p)
        x = (np.sin(2 * np.pi * f * tt + 1.8 * np.exp(-tt / 0.15) * np.sin(2 * np.pi * f * 3.53 * tt))
             + 0.25 * np.sin(2 * np.pi * f * 2.41 * tt) * np.exp(-tt / 0.2))
        x = x * np.exp(-tt / (l * 0.4)) + 0.4 * _bp(rng.standard_normal(n), 5000, 15000) * np.exp(-tt / 0.001)
        _place(out, x * np.minimum(1, tt / 0.0004), t, v, 0.1)
    return out


def thoomp(ns, total):
    """A candy cannon: a hollow tube "thoomp" (a deep pitch-dropping body and a cork pop), a blast of air."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(107)
    for t, l, p, v in ns:
        n = int(l * SR)
        tt = np.arange(n) / SR
        body = np.sin(2 * np.pi * np.cumsum(hz(p) * (1 + 2.5 * np.exp(-tt / 0.015))) / SR) * np.exp(-tt / 0.11) * 1.5
        tube = np.sin(2 * np.pi * np.cumsum(hz(p + 19) * (1 - 0.3 * np.minimum(1, tt / 0.1))) / SR) * np.exp(-tt / 0.06) * 0.5
        air = _lp(rng.standard_normal(n), 2500) * np.exp(-tt / 0.05) * 0.8
        _place(out, (body + tube + air) * np.minimum(1, tt / 0.0005), t, v, 0)
    return out


def mmm(ns, total):
    """A giant's low, happy "mmm" (closed mouth): a buzzy pulse low-passed into a nasal hum (a 250 Hz murmur formant),
    sliding up a little and back down, with a slow vibrato."""
    out = np.zeros((2, int(total * SR)), np.float32)
    for t, l, p, v in ns:
        n = int(l * SR)
        tt = np.arange(n) / SR
        u = tt / l
        f = hz(p) * (1 + 0.12 * np.sin(np.pi * u)) * (1 + 0.012 * np.sin(2 * np.pi * 5.5 * tt))
        ph = np.cumsum(f) / SR
        saw = 2 * (ph % 1) - 1
        x = _bp(_lp(saw, 900, 2), 120, 700) + 0.3 * np.sin(2 * np.pi * ph)
        env = np.minimum(1, tt / 0.06) * np.minimum(1, (l - tt) / 0.25).clip(0)
        _place(out, x * env, t, v, 0)
    return out


def chomp(ns, total):
    """A big bite: a deep thump with a crisp crust crunch on top, then a soft jaw close."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(109)
    for t, l, p, v in ns:
        n = int(l * SR)
        tt = np.arange(n) / SR
        thump = np.sin(2 * np.pi * np.cumsum(hz(p) * (1 + np.exp(-tt / 0.02))) / SR) * np.exp(-tt / 0.08) * 1.3
        bite = _bp(rng.standard_normal(n), 1500, 7000) * np.exp(-tt / 0.03) * 0.7
        _place(out, (thump + bite) * np.minimum(1, tt / 0.0005), t, v, 0)
    return out


def crumbs(ns, total):
    """Cake crumbs pattering down: sparse tiny soft crackles, spread wide, thinning out."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(113)
    for t, l, p, v in ns:
        for j in range(int(l * 70)):
            st = t + l * rng.random() ** 1.5
            m = int(rng.uniform(.002, .006) * SR)
            f0 = rng.uniform(1500, 5000)
            x = _bp(rng.standard_normal(m), f0, f0 * 1.6) * np.exp(-np.arange(m) / SR / 0.0015)
            _place(out, x * rng.uniform(.3, 1), st, v, rng.uniform(-.9, .9))
    return out


def bwomp(ns, total):
    """A rubbery "nope": a soft square-ish tone sliding down a fourth with a wobble, low-passed."""
    out = np.zeros((2, int(total * SR)), np.float32)
    for t, l, p, v in ns:
        n = int(l * SR)
        tt = np.arange(n) / SR
        f = hz(p) * (1.33 - 0.33 * np.minimum(1, tt / (l * .7))) * (1 + 0.03 * np.sin(2 * np.pi * 16 * tt))
        x = np.tanh(3 * np.sin(2 * np.pi * np.cumsum(f) / SR))
        x = _lp(x, 1200) * np.minimum(1, tt / 0.003) * np.exp(-tt / (l * .5))
        _place(out, x, t, v, 0)
    return out


def clinks(ns, total):
    """Candy coins clinking: a few short bright two-partial pings scattered over the note."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(127)
    m = int(0.08 * SR)
    tt = np.arange(m) / SR
    for t, l, p, v in ns:
        for j, st in enumerate([t] + list(t + l * np.sort(rng.random(5)) * .6)):
            f = hz(p) * rng.uniform(.85, 1.2)
            x = (np.sin(2 * np.pi * f * tt) + .5 * np.sin(2 * np.pi * f * 2.7 * tt)) * np.exp(-tt / .02) * np.minimum(1, tt / .0003)
            _place(out, x * (1 if j == 0 else rng.uniform(.4, .8)), st, v, rng.uniform(-.6, .6))
    return out


def tick(ns, total):
    """A tiny bright tick: a 2 ms click and a very short high ping."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(131)
    for t, l, p, v in ns:
        n = int(l * SR)
        tt = np.arange(n) / SR
        x = np.sin(2 * np.pi * hz(p) * tt) * np.exp(-tt / .008) + _bp(rng.standard_normal(n), 4000, 12000) * np.exp(-tt / .0008) * .5
        _place(out, x * np.minimum(1, tt / .0002), t, v, 0)
    return out


# ---- the sounds: name -> (seconds, peak dBFS, parts [(instrument, notes in s, gain dB)], description)
def sounds():
    S = {}
    S["CatapultLaunch"] = (0.8, -1.5, [
        (twang, [(0, .5, 50, 120)], 0), (whoosh, [(.04, .7, 64, 110)], -4),
        ("sfz:xylophone_hard", [(.05, .1, 62, 100), (.12, .1, 69, 104), (.19, .2, 74, 110)], -7),
        (fizz, [(.1, .5, 80, 80)], -16)],
        "The big spoon lets go: a sprung metal thwang (D3, wobbling and settling), a whoosh up, and a quick xylophone "
        "D-A-D climbing with you.")
    S["CatapultLand"] = (0.4, -3.0, [
        (squish, [(0, .35, 43, 120)], 0), (pop, [(.03, .1, 81, 90)], -9),
        (shimmer, [(.06, .1, 98, 70), (.1, .1, 102, 60)], -16)],
        "Landing on top of your cake: a soft frosting squish with a little candy pop and two sprinkles.")
    S["UmbrellaOpen"] = (0.45, -3.0, [
        (fwump, [(0, .3, 50, 120)], 0), (pop, [(.01, .1, 74, 100)], -6),
        ("sfz:xylophone_hard", [(.05, .1, 81, 96), (.11, .25, 86, 104)], -8)],
        "The cotton-candy umbrella pops open: a soft fabric fwump with a candy pop and a xylophone A-D going up.")
    S["UmbrellaLand"] = (0.3, -5.0, [
        (squish, [(0, .25, 45, 104)], 0), (fwump, [(.03, .2, 55, 80)], -8)],
        "Touch-down under the umbrella: a soft padded thump and the canopy folding with a small fwump.")
    S["RocketLaunch"] = (1.1, -1.5, [
        (pop, [(0, .1, 62, 124)], 0), (fizz, [(0, 1.0, 80, 120)], -3), (whoosh, [(.02, 1.0, 64, 120)], -2),
        ("sfz:xylophone_hard", [(.1 + k * .06, .1, p, 96 + 2 * k) for k, p in enumerate((62, 66, 69, 74, 78, 81, 86))],
         -9)],
        "The soda rocket fires you out of the pit: a cork pop, a big pop-rock fizz trail and a whoosh, with a fast "
        "xylophone run up the D major chord.")
    S["RocketLand"] = (0.4, -2.5, [
        (squish, [(0, .35, 40, 124)], 0), ("sfz:xylophone_hard", [(.04, .2, 74, 100)], -10)],
        "Back by the jar: a bouncy thud with a single xylophone D on top.")
    S["Hire"] = (1.0, -4.0, [
        (bell, [(0, .9, 93, 118)], 0), (pop, [(.02, .1, 79, 96)], -10),
        ("sfz:xylophone_hard", [(.16, .1, 74, 104), (.26, .1, 81, 104), (.36, .5, 86, 112)], -4),
        ("gm:steel_drums", chord(.36, .5, (74, 78, 81), 96), -12)],
        "A new chef: a kitchen service bell (\"ding!\", A6) and a xylophone ta-da D-A-D with a steel-drum D major "
        "chord under the last note.")
    S["CannonFire"] = (0.6, -2.0, [
        (thoomp, [(0, .5, 38, 124)], 0), (pop, [(.01, .1, 69, 110)], -6), (fizz, [(.04, .5, 80, 100)], -10)],
        "The candy cannon at the end of the line: a hollow tube thoomp (D2) and a cork pop, with a pop-rock fizz trail "
        "after the candy. It repeats, so it stays short.")
    S["PerfectShot"] = (1.0, -1.5, [
        ("sfz:xylophone_hard", [(0, .08, 74, 104), (.06, .08, 78, 106), (.12, .08, 81, 108), (.18, .6, 86, 116)], 0),
        ("gm:steel_drums", chord(.18, .6, (74, 78, 81, 86), 104), -8),
        (pop, [(0, .1, 86, 100)], -8),
        (shimmer, [(.2 + k * .05, .1, (98, 102, 105, 110)[k % 4], 84) for k in range(10)], -10)],
        "A perfect shot: a quick xylophone D-F#-A-D (the hook's head) landing on a steel-drum D major chord, a candy "
        "pop on the hit and a sparkle tail.")
    S["GiantYum"] = (1.3, -1.5, [
        (chomp, [(0, .3, 36, 124)], 0), (crunch, [(.01, .25, 60, 90)], -8),
        (mmm, [(.25, 1.0, 38, 120)], -2),
        (shimmer, [(.35 + k * .07, .1, (98, 105, 102, 110)[k % 4], 74) for k in range(8)], -14)],
        "The giant loves it: a deep bite with a crust crunch, then a low, happy \"mmm\" (D2 sliding up and back) "
        "under a few sparkles. Synthesized voice: needs the user's ears.")
    S["LayerBreak"] = (0.6, -2.0, [
        (crunch, [(0, .45, 60, 124)], 0), (squish, [(.06, .4, 36, 120)], -3)],
        "The pit floor gives way: a sugar-glass crunch and a deep drop thud. No tune, so it sits under the 05 New "
        "Layer jingle without clashing.")
    # ---- every other Sfx.luau key (HQ v7: no Roblox stand-ins shared with Breakout)
    S["DigThock"] = (0.12, -6.0, [(squish, [(0, .1, 52, 110)], 0), (crunch, [(0, .08, 60, 60)], -14)],
                     "A spoon digging into cake: a soft dull thock with a few crumbs. The most frequent sound: soft.")
    S["DigCrumb"] = (0.22, -12.0, [(crumbs, [(0, .2, 60, 100)], 0)],
                     "Crumbs falling: a light sprinkle of tiny crackles.")
    S["Break"] = (0.32, -3.0, [(crunch, [(0, .25, 60, 120)], 0), (squish, [(0, .25, 40, 110)], -4)],
                  "A cake block breaks: a sugar-crust crunch over a soft thud.")
    S["BreakPop"] = (0.12, -5.0, [(pop, [(0, .1, 74, 120)], 0)], "The block's last bit pops away: a candy pop.")
    S["Candy"] = (0.25, -4.0, [
        ("sfz:xylophone_hard", [(0, .15, 86, 112)], 0), (pop, [(0, .1, 81, 100)], -6)],
        "A candy found: a bright xylophone D7 ping with a candy pop. (The code climbs its pitch in a chain: on D, "
        "so the climb starts in key.)")
    S["Gem"] = (0.45, -8.5, [
        (shimmer, [(0, .1, 98, 110), (.05, .1, 105, 100), (.1, .1, 110, 90)], 0),
        ("gm:steel_drums", [(0, .4, 81, 104), (.06, .4, 86, 108)], -4), ("sfz:glockenspiel", [(.06, .3, 93, 96)], -10)],
        "A gem: a glassy sparkle and a steel-drum A-D going up with a glockenspiel glint.")
    gl = [(k * .03, .12, p, 78 + 3 * k) for k, p in enumerate((74, 78, 81, 86, 90, 93, 98))]
    S["Golden"] = (0.9, -4.0, [
        ("sfz:glockenspiel", gl, -2), ("sfz:xylophone_hard", [(.22, .1, 86, 110), (.3, .5, 93, 116)], 0),
        ("gm:steel_drums", chord(.3, .5, (74, 78, 81), 100), -10),
        (shimmer, [(.2 + k * .05, .1, (98, 102, 105, 110)[k % 4], 84) for k in range(10)], -10)],
        "A golden candy: a glockenspiel run up the D major chord, a hard xylophone D-A on top, a steel-drum chord and "
        "a sparkle tail.")
    S["Full"] = (0.4, -10.0, [
        ("gm:steel_drums", [(0, .15, 81, 104), (.12, .3, 74, 100)], 0), (squish, [(.12, .25, 40, 100)], -6)],
        "Your bag is full: a steel-drum A falling to D, and a soft thud.")
    S["Nope"] = (0.22, -6.0, [(bwomp, [(0, .2, 50, 116)], 0)], "Can't do that: a rubbery downward bwomp.")
    S["Sell"] = (0.7, -3.0, [
        (clinks, [(0, .4, 98, 110)], 0), ("sfz:xylophone_hard", [(.08, .1, 81, 104), (.16, .4, 86, 110)], -4),
        (bell, [(.16, .4, 98, 90)], -12), (pop, [(0, .1, 74, 100)], -8)],
        "Candy sold: a handful of candy-coin clinks, a xylophone A-D and a little shop bell.")
    S["CoinTick"] = (0.06, -10.0, [(tick, [(0, .05, 98, 110)], 0)],
                     "One coin counting up: a tiny bright tick (repeats fast, so it's very short and soft).")
    S["Upgrade"] = (0.8, -2.0, [
        ("sfz:xylophone_hard", [(0, .08, 74, 104), (.07, .08, 78, 106), (.14, .08, 81, 108), (.21, .5, 86, 114)], 0),
        ("synth:pluck", chord(.21, .5, (62, 66, 69, 74), 100), -8), (pop, [(.21, .1, 86, 96)], -10),
        (shimmer, [(.24 + k * .06, .1, (98, 102, 105)[k % 3], 76) for k in range(6)], -12)],
        "An upgrade: a quick xylophone D-F#-A-D onto a plucky D major chord, a pop and sparkles.")
    S["Rush"] = (0.7, -3.0, [
        (fizz, [(0, .6, 80, 120)], 0), (whoosh, [(0, .6, 64, 110)], -3), (pop, [(0, .1, 62, 124), (.55, .1, 86, 110)], -4)],
        "Sugar Rush starts: a cork pop, a rising fizz and whoosh, a pop at the top (the 04 Sugar Rush jingle plays over "
        "it).")
    S["Click"] = (0.05, -8.0, [(pop, [(0, .04, 86, 110)], 0)], "A button: a tiny gumdrop pop.")
    S["Open"] = (0.2, -8.0, [(pop, [(0, .05, 79, 104)], 0), ("sfz:xylophone_hard", [(.04, .12, 86, 96)], -6),
                              (whoosh, [(0, .18, 64, 80)], -10)],
                 "A menu opens: a pop and a xylophone D going up with a little whoosh.")
    S["Close"] = (0.18, -9.0, [(pop, [(0, .05, 74, 100)], 0), ("sfz:xylophone_hard", [(.04, .1, 81, 90)], -6),
                                (whoosh, [(0, .16, 40, 80)], -10)],
                  "A menu closes: a softer pop and a lower xylophone A with the whoosh going down.")
    S["Toast"] = (0.32, -7.0, [("sfz:xylophone_hard", [(0, .1, 81, 100), (.08, .2, 86, 104)], 0)],
                  "A note pops up: a two-note xylophone A-D ding.")
    S["NewCandy"] = (0.8, -3.0, [
        (pop, [(0, .1, 79, 110)], -4),
        ("sfz:xylophone_hard", [(.03 + k * .06, .12, p, 100 + 2 * k) for k, p in enumerate((74, 78, 81, 86, 90))], 0),
        ("gm:steel_drums", [(.27, .45, 86, 100)], -9),
        (shimmer, [(.3 + k * .05, .1, (98, 102, 105, 110)[k % 4], 80) for k in range(8)], -11)],
        "A new kind of candy discovered: a pop, a xylophone run D-F#-A-D-F#, a steel-drum D and sparkles.")
    S["Core"] = (1.3, -1.5, [
        (crunch, [(0, .7, 60, 127)], 0), (thoomp, [(0, .9, 31, 127)], -2), (fizz, [(.05, 1.0, 80, 110)], -8),
        (shimmer, [(.1 + k * .05, .1, (98, 102, 105, 110)[k % 4], 84) for k in range(16)], -12)],
        "The core cracks: a huge sugar-glass crunch over a deep boom, a fizz and a shower of sparkles (the 07 Core "
        "Cracked jingle plays over it: wire Music.sting(\"core\")).")
    S["Step"] = (0.35, -5.0, [
        ("sfz:xylophone_hard", [(0, .1, 81, 104), (.07, .25, 86, 110)], 0), (pop, [(0, .08, 86, 96)], -8)],
        "An objective step done: a xylophone A-D up and a pop.")
    return S


# file key -> Sfx.luau key where they differ (the rest are the same; the files get the Candy prefix)
SLOT = {"LayerBreak": "Layer", "RocketLaunch": "Rocket", "RocketLand": "Land"}
PREFIX = "Candy"


LOOPS = {"UmbrellaGlide": (2.4, -8.0, "The float under the umbrella: a soft airy breeze, the canopy fluttering a "
                                         "little. Seamless loop (Looped = true), quiet; fade it in over 0.15 s.")}


def save(y, name):
    """Stereo .ogg + preview/<name>.wav, each written to a temp name and renamed (nothing half-written)."""
    y = np.asarray(y, np.float32)
    (OUT / "preview").mkdir(parents=True, exist_ok=True)
    for final in (OUT / f"{name}.ogg", OUT / "preview" / f"{name}.wav"):
        tmp = final.with_name(f".{final.stem}.tmp{final.suffix}")
        write_audio(y, tmp)
        os.replace(tmp, final)


def page(info):
    rows = "".join(
        f'<tr><td><b>{html.escape(i["name"])}</b><br><span class="m">{html.escape(i["desc"])}</span></td>'
        f'<td>{i["seconds"]} s{" loop" if i["loop"] else ""}<br><span class="m">{i["lufs"]} LUFS, peak {i["peak_db"]} dBFS'
        f'</span></td><td><audio controls preload="metadata" {"loop " if i["loop"] else ""}'
        f'src="{html.escape(i["name"])}.ogg"></audio></td></tr>' for i in info)
    return ('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Candy Core SFX</title>\n<style>:root{--bg:#fff5f8;--fg:#2a1a22;--line:#f0d3de;--m:#7d6470}'
            '@media (prefers-color-scheme:dark){:root{--bg:#1a1216;--fg:#f3e6ec;--line:#3e2a33;--m:#a8909b}}'
            'body{font:15px/1.5 system-ui;background:var(--bg);color:var(--fg);max-width:900px;margin:24px auto;'
            'padding:0 16px}table{border-collapse:collapse;width:100%}td{border:1px solid var(--line);padding:8px;'
            'vertical-align:top}.m{color:var(--m);font-size:.9em}audio{width:260px;max-width:100%}</style>\n'
            '<h1>Candy Core sound effects</h1><p class="m">The v4 actions: catapult, umbrella glide, rocket, hire, '
            'cannon, the giant\'s bite.</p>\n<table>' + rows + '</table>\n')


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    info = []
    for name, (secs, peak, parts, desc) in sounds().items():
        y = finish_shot(C.render(parts, 60, secs, False, -16), secs, peak, mono=False, fade=0.25)
        info.append((name, y, False, desc))
    for name, (secs, peak, desc) in LOOPS.items():
        y = breeze(secs)
        y = (y / np.abs(y).max() * 10 ** (peak / 20)).astype(np.float32)
        info.append((name, y, True, desc))
    rows = []
    for name, y, loop, desc in info:
        save(y, PREFIX + name)
        _, pk, jump = C.check(y, loop)
        lu = loudness(np.pad(y, ((0, 0), (0, max(0, int(.45 * SR) - y.shape[1])))))
        row = {"name": PREFIX + name, "slot": SLOT.get(name, name), "game": "Candy Core", "seconds": round(y.shape[1] / SR, 3),
               "loop": loop, "lufs": round(float(lu), 1), "peak_db": pk, "desc": desc}
        if loop:
            row["loop_jump"] = jump
        rows.append(row)
        print(row, flush=True)
    (OUT / "info.json").write_text(json.dumps(rows, indent=1))
    (OUT / "index.html").write_text(page(rows), encoding="utf-8")
