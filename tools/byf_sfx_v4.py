"""Boss Your Friends sound effects v4 (2026-12-14, relayed by HQ v96): the five keys the user sent back after the v3
listen, as three options (A-C) each. Built on tools/byf_sfx_v3.py (render, pick, page, notes); everything else is the
v3 folder's file unchanged.

Output: listening/boss-your-friends-sfx-v4/ (git-ignored), same layout as v3.
Usage: python tools/byf_sfx_v4.py [key ...]                  render (all: also copies the kept keys, A by default)
       python tools/byf_sfx_v4.py --pick OrbPick=B ...       export the user's picks
       python tools/byf_sfx_v4.py --page                     rebuild index.html + notes.md
Checks: python tools/byf_sfx_v3_verify.py sheet.png listening/boss-your-friends-sfx-v4
"""
import json
import shutil
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import byf_sfx_v3 as V3  # noqa: E402

B, W, P, SR = V3.B, V3.W, V3.P, V3.SR
TBN = W.TBN


# ---------------------------------------------------------------- OrbPick: a soft energy hum, never tiring
def hum(tt, f, rng, harmonics=(1.0, 0.25, 0.06)):
    """A chorused soft tone at f (scalar or per-sample), three slightly detuned voices."""
    f = np.broadcast_to(f, tt.shape)
    out = np.zeros(len(tt))
    for d in (1.0, 1.0023, 0.9977):
        ph = 2 * np.pi * np.cumsum(f * d) / SR + rng.uniform(0, 2 * np.pi)
        for n, a in enumerate(harmonics, 1):
            out += a * np.sin(n * ph)
    return out


def orb_a(rng, v):
    """A: v3's synth hum made rounder: lower note, slower bloom, smaller glide, no fizz."""
    f0 = [220, 247, 208, 233][v % 4]
    sec = 0.6
    tt = B.t(sec)
    env = np.sin(np.pi / 2 * np.minimum(1, tt / 0.09)) ** 2 * np.exp(-np.maximum(0, tt - 0.09) / 0.15)
    tone = hum(tt, f0 * (1 + 0.25 * (1 - np.exp(-tt / 0.1))), rng)
    noise = rng.standard_normal(len(tt))
    breathy = B.bp(noise, f0 * 1.25, f0 * 1.4, 4) + 0.3 * B.bp(noise, f0 * 2.5, f0 * 2.8, 4)
    y = B.mix(sec, (B.lp(tone * env, 1500), 0, 0), (breathy * env, 0, -5))
    return B.verb(y, 0.35, 0.12)


def orb_b(rng, v):
    """B: two warm layers (a note and the fifth above it) swelling in one after the other and settling; no glide."""
    f0 = [196, 220, 185, 208][v % 4]
    sec = 0.65
    tt = B.t(sec)

    def swell(delay, rise, tau):
        u = np.maximum(0, tt - delay)
        return np.sin(np.pi / 2 * np.minimum(1, u / rise)) ** 2 * np.exp(-np.maximum(0, u - rise) / tau)

    low = B.lp(hum(tt, f0, rng), 1200) * swell(0.0, 0.12, 0.16)
    high = B.lp(hum(tt, f0 * 1.5, rng, (1.0, 0.15)), 1800) * swell(0.05, 0.14, 0.12)
    breathy = B.bp(rng.standard_normal(len(tt)), f0 * 1.8, f0 * 2.2, 4) * swell(0.02, 0.13, 0.14)
    return B.verb(B.mix(sec, (low, 0, 0), (high, 0, -5), (breathy, 0, -7)), 0.35, 0.12)


def orb_c(rng, v):
    """C: v3 A's hum + a very soft recorded air puff."""
    puff = B.lp(B.cut(B.pitch(V3.at_peak(P("mv_lightwhoosh"), 0.12), [1.0, 0.92, 1.08, 0.96][v % 4]), 0.35, 0.5), 3500)
    return B.mix(0.6, (V3.r_orb(rng, v), 0.02, 0), (puff, 0, -13))


# ---------------------------------------------------------------- TesterHit: a cartoon carnival bonk
def bonk(rng, v, name, length, low_db):
    """A recorded cartoon knock with the low end of a recorded heavy impact under it for weight."""
    top = B.cut(B.pitch(V3.at_peak(P(name), 0.004), [1.0, 0.84, 1.16][v % 3]), length, 0.4)
    low = B.dec(B.lp(V3.at_peak(P("h3_hardheavy")), 220), 0.07)
    y = B.mix(length + 0.15, (top, 0, 0), (low, 0, low_db))
    y = B.hp(B.lp(B.sat(y / np.abs(y).max(), 3.0), 7000), 45)  # a short knock needs a denser body to sound as loud
    return B.verb(y, 0.35, 0.09)


def testerhit_a(rng, v):
    return bonk(rng, v, "bonk_head", 0.45, -5)


def testerhit_b(rng, v):
    tap = bonk(rng, v, "bonk_once", 0.3, -5)
    wood = B.lp(B.pitch(B.S("wood", rng, k=v), [0.6, 0.5, 0.7][v % 3]), 4000)  # a hollow knock under the tap, for body
    return B.mix(len(tap) / SR, (tap, 0, 0), (wood, 0, -4))


def testerhit_c(rng, v):
    return bonk(rng, v, "bonk_hammer", 0.7, -6)


# ---------------------------------------------------------------- TesterRise: a cartoony climb
def long_enough(x, sec):
    """Repeat a take with a 10 ms crossfade until it lasts `sec`."""
    n, w = int(sec * SR), int(0.01 * SR)
    ramp = np.linspace(0, 1, w)
    y = x.copy()
    while len(y) < n:
        y = np.concatenate([y[:-w], y[-w:] * ramp[::-1] + x[:w] * ramp, x[w:]])
    return y


def climb(x, r0, r1, sec=0.85):
    """`sec` seconds of x, speeding and pitching up from ratio r0 to r1."""
    return B.cut(B.glide(long_enough(x, sec * (r0 + r1) / 2 + 0.05)[: int((sec * (r0 + r1) / 2 + 0.02) * SR)], r0, r1),
                 sec, 0.06)


def testerrise_a(rng, v):
    """A: v3 A's ratchet, gliding much wider, with the clicks getting louder to the top."""
    lo, hi = [(0.55, 2.8), (0.6, 3.0), (0.5, 2.6)][v % 3]
    rat = climb(B.S("ratchet_fast", rng, k=v), lo, hi)
    rat = B.lp(rat * np.linspace(0.45, 1.0, len(rat)), 8000)
    rise = W.air(0.85, 250, 4500, rng, 0.95, 0.0, 0.6, 9000, env=lambda u: 0.15 + 0.85 * u)
    return B.mix(0.88, (rat, 0, 0), (rise, 0, -6))


def testerrise_b(rng, v):
    """B: a zip-up: a recorded guiro scrape speeding up as it climbs."""
    lo, hi = [(0.6, 2.6), (0.65, 2.8), (0.55, 2.4)][v % 3]
    g = climb(W.SV("../VCSL/Idiophones/Struck Idiophones/Guiro", "Guiro_Fast*.wav", k=0), lo, hi)
    g = g * np.linspace(0.5, 1.0, len(g))
    rise = W.air(0.85, 300, 5000, rng, 0.95, 0.0, 0.6, 9000, env=lambda u: 0.15 + 0.85 * u)
    return B.mix(0.88, (g, 0, 0), (rise, 0, -5))


def testerrise_c(rng, v):
    """C: a recorded trombone sliding up more than an octave: the circus climb."""
    note = ["A#2", "C3", "A2"][v % 3]
    x = W.SV(TBN + "Sustain", f"Trombone_Sustain_{note}_v3_1.wav", k=0)
    x = x[int(np.argmax(np.abs(x) > 0.1 * np.abs(x).max())):]
    y = climb(x, 0.8, 2.0)
    u = np.linspace(0, 1, len(y))
    y = W.wah(y, 0.35 + 0.65 * u, 700) * (0.55 + 0.45 * u) * np.minimum(1, u / 0.04)
    return B.verb(y, 0.3, 0.08)


# ---------------------------------------------------------------- TesterBell: the boxing ring
def strikes(rng, v, name, ratio, times, tail, ring):
    """A recorded bell struck again and again (each strike: the bell + a hard hammer clank), ringing on after."""
    ding = B.cut(B.pitch(V3.at_peak(P(name), 0.002), ratio * [1.0, 0.96, 1.04][v % 3]), tail, 0.4)
    ding = B.dec(ding, ring)
    clank = B.dec(B.pitch(B.S("anvil", rng, k=v), 1.3), 0.035)
    layers = []
    for i, at in enumerate(times):
        g = 0 if i == len(times) - 1 else -2
        layers += [(ding, at, g), (clank, at, g - 11)]
    return B.verb(B.mix(tail + times[-1], *layers), 0.4, 0.08)


def testerbell_a(rng, v):
    """A: two quick strikes: ding-ding."""
    return strikes(rng, v, "bell_ding", 0.72, [0.0, 0.24], 2.0, 0.7)


def testerbell_b(rng, v):
    """B: a recorded three-strike bell, pitched down to ring size: ding-ding-ding."""
    x = P("bell_opening")
    x = x[max(0, int(np.argmax(np.abs(x) > 0.15)) - 40):]  # to the first strike
    ding = B.cut(B.pitch(x, [0.75, 0.72, 0.79][v % 3]), 1.6, 0.25)
    return B.verb(ding, 0.4, 0.08)


def testerbell_c(rng, v):
    """C: a big gong bell struck twice, lower and heavier."""
    return strikes(rng, v, "bell_fx", 1.2, [0.0, 0.27], 2.2, 0.8)


# ---------------------------------------------------------------- TesterFail: falling trombone
def tbn_note(note, sec, bend=1.0):
    """One trombone note with a plunger 'wah' opening and closing; bend < 1 sags the pitch at the end."""
    x = W.SV(TBN + "Sustain", f"Trombone_Sustain_{note}_v3_1.wav", k=0)
    x = x[int(np.argmax(np.abs(x) > 0.1 * np.abs(x).max())):]
    n = int(sec * SR)
    u = np.linspace(0, 1, n)
    ratio = 1 + (bend - 1) * np.clip((u - 0.35) / 0.65, 0, 1)
    pos = np.cumsum(ratio)
    y = np.interp(pos, np.arange(len(x)), x)
    mute = np.minimum(1, u * sec / 0.12) * np.clip(1 - (u - 0.55) / 0.45, 0, 1) ** 0.6
    env = np.minimum(1, u * sec / 0.03) * np.clip((1 - u) * sec / 0.09, 0, 1)
    return W.wah(y, 0.15 + 0.85 * mute, 500) * env


def testerfail_a(rng, v):
    """A: two trombone notes down, the second long and sagging: 'wah... waaah'."""
    hi, lo = [("D3", "A#2"), ("C3", "G2")][v % 2]
    return B.verb(B.mix(1.5, (tbn_note(hi, 0.42), 0, 0), (tbn_note(lo, 0.95, 2 ** (-3 / 12)), 0.47, 0)), 0.4, 0.1)


def testerfail_b(rng, v):
    """B: the recorded 'wah wah wah waaah' sad trombone."""
    return V3.testerfail_c(rng, v)


def testerfail_c(rng, v):
    """C: a recorded 'fail trombone' sting, trimmed to where it has died away."""
    return B.cut(B.pitch(P("f3_failtbn"), [1.0, 0.93][v % 2]), 1.6, 0.3)


# ---------------------------------------------------------------- wiring
V3.VER, V3.PREV = "v4", "v3"
V3.LOUD = ["TesterHit"]
V3.V2 = V3.OUT  # the previous round's folder
V3.OUT = B.ROOT / "listening" / "boss-your-friends-sfx-v4"
V3.OPT = V3.OUT / "options"
V3.LICENCE = V3.LICENCE.replace("byf_sfx_v3.py", "byf_sfx_v4.py")
V3.OPTS = {
    "OrbPick": {"A": (orb_a, "synth hum, lower and rounder, slower bloom, no fizz"),
                "B": (orb_b, "two warm hum layers swelling and settling, no glide"),
                "C": (orb_c, "v3 A's hum + a very soft recorded air puff")},
    "TesterHit": {"A": (testerhit_a, "cartoon head bonk + low weight"),
                  "B": (testerhit_b, "cartoon hammer tap (short) + low weight"),
                  "C": (testerhit_c, "cartoon hammer (bigger) + low weight")},
    "TesterRise": {"A": (testerrise_a, "ratchet climbing much wider and quicker"),
                   "B": (testerrise_b, "zip-up: guiro scrape speeding up"),
                   "C": (testerrise_c, "trombone sliding up")},
    "TesterBell": {"A": (testerbell_a, "ring bell: ding-ding"),
                   "B": (testerbell_b, "ring bell: ding-ding-ding"),
                   "C": (testerbell_c, "big gong bell: dong-dong")},
    "TesterFail": {"A": (testerfail_a, "two trombone notes down"),
                   "B": (testerfail_b, "wah wah wah waaah"),
                   "C": (testerfail_c, "stock fail trombone")},
}
V3.WORDS = {
    "OrbPick": "the synth is closer to what im looking for",
    "TesterHit": "something more like a bonk cartoony carnival effect",
    "TesterRise": "something more like a cartoony carnival effect",
    "TesterBell": "more like a boxing ring ding ding",
    "TesterFail": "a 2 note trombone or a wah wah",
}


def kept():
    """Every key not redone here: the v3 folder's file and info row, unchanged."""
    prev = json.loads((V3.V2 / "info.json").read_text())
    ip = V3.OUT / "info.json"
    info = json.loads(ip.read_text()) if ip.exists() else {}
    V3.KEPT = {}
    for key in prev:
        if key in V3.OPTS:
            continue
        for r in prev[key]["variants"]:
            shutil.copy2(V3.V2 / r["file"], V3.OUT / r["file"])
        info[key] = {**prev[key], "v4": "kept: v3 file unchanged"}
    ip.write_text(json.dumps(info, indent=1, default=float))


V3.KEPT = {"all other keys": "the v3 files, including your v3 picks"}


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "--pick":
        V3.pick({a.split("=")[0]: (a.split("=")[1], "user") for a in args[1:]})
    else:
        if args[:1] != ["--page"]:
            V3.render(set(args))
            if not args:
                words = V3.KEPT
                kept()
                V3.KEPT = words
                V3.pick({k: ("A", "default until the user picks") for k in V3.OPTS})
        db = json.loads((V3.OUT / "options.json").read_text())
        V3.page(db)
        V3.notes(db)
