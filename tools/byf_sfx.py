"""Boss Your Friends sound effects v1 (requests/BossYourFriends.md, v4 update 2026-12-14; tells: docs/BYF_SFX_TELLS.md).

Every physical sound is built from recorded CC0 props (VCSL, Versilian Studios: anvil, brake drums, slapstick, ratchet,
timpani, bass drum, woodblock, claps, cymbals, a hand siren, a toy train whistle, a didgeridoo, an ocean drum...), cut,
re-pitched and layered (transient + body + tail); synthesis is used only where nature is noise or energy (air, water,
sparks, the eye laser) and is shaped like the real thing. Each key gets 3-5 variants built from different takes, levelled
to its family's loudness (momentary max, LUFS-M) and measured against the tells list.

Output: listening/boss-your-friends-sfx-v1/<Key>_<n>.ogg (44.1 kHz mono) + info.json + index.html (the listening sheet).
Usage: python tools/byf_sfx.py [key ...]   (no keys = all)
"""
import json
import sys
from fractions import Fraction
from glob import glob
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, lfilter, resample_poly, sosfilt, welch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mouthmixer.arrange.instruments import root as _inst_root  # noqa: E402
from mouthmixer.arrange.render import write_audio  # noqa: E402

SR = 44100
V = Path(_inst_root()) / "VCSL"
OUT = ROOT / "listening" / "boss-your-friends-sfx-v1"
ST = "Idiophones/Struck Idiophones/"
TW = "Aerophones/Edge-blown Aerophones/Train Whistle, Toy"
MB = "Membranophones/Struck Membranophones/"
LIB = {
    "anvil": (ST + "Anvil", "*.wav"), "brake": (ST + "Brake Drum", "*Hammer*.wav"),
    "brake_yarn": (ST + "Brake Drum", "*YarnM*.wav"), "brake_bow": (ST + "Brake Drum", "*Bowed*.wav"),
    "slap": (ST + "Slapstick", "slapstick_rr*.wav"), "ratchet": (ST + "Ratchet", "*Crank*.wav"),
    "ratchet_fast": (ST + "Ratchet", "*Fast*.wav"), "flex": (ST + "Flexatone", "flexatone[12].wav"),
    "flex_fast": (ST + "Flexatone", "flexatone_fast.wav"), "flex_slap": (ST + "Flexatone", "flexatone_slap*.wav"),
    "vibraslap": (ST + "Vibraslap", "*.wav"), "gong": (ST + "Gong 1", "gong_f*.wav"),
    "gong_scrape": (ST + "Gong 1", "gong_scrape*.wav"), "crash": (ST + "Clash Cymbals 1", "*ff*.wav"),
    "wood": (ST + "Woodblock", "*.wav"), "guiro": (ST + "Guiro", "Guiro_Fast*.wav"),
    "claves": (ST + "Claves", "Claves*_Hit_*.wav"), "claps": (ST + "Claps", "Clap_rr*.wav"),
    "tri": (ST + "Triangles", "Triangle*_Hit_v*.wav"), "cowbell": (ST + "Cowbells", "*Hit*.wav"),
    "chimes": (ST + "Tubular Bells 1", "*ff*.wav"), "glock": (ST + "Glockenspiel", "glock_loud_*.wav"),
    "xylo": (ST + "Xylophone", "Xylo_Hard_*_ff_*.wav"), "siren": ("Aerophones/Free Aerophones/Siren", "*.wav"),
    "train_fall": (TW, "*Fall*.wav"), "train_short": (TW, "*Short*.wav"),
    "didg": ("Aerophones/Lip Aerophones/Didgeridoo", "*Bark*.wav"),
    "ocean": ("Membranophones/Other Membranophones/Ocean Drum", "*.wav"),
    "bd": (MB + "Bass Drum 1", "*.wav"), "timp": (MB + "Timpani 1", "*Hit*.wav"), "tom": (MB + "Tom 1", "*HitM*.wav"),
}
USED = set()
_cache = {}


# ---------------------------------------------------------------- samples
def files(name):
    folder, pat = LIB[name]
    out = sorted(glob(str(V / folder / pat))) or sorted(glob(str(V / folder / "**" / pat), recursive=True))
    if not out:
        raise FileNotFoundError(f"{name}: {folder}/{pat}")
    return out


def load(path):
    if path not in _cache:
        x, sr = sf.read(path, always_2d=True)
        x = x.mean(axis=1)
        if sr != SR:
            x = resample_poly(x, SR, sr)
        a = np.abs(x)
        i = int(np.argmax(a > a.max() * 10 ** (-50 / 20)))
        x = x[max(0, i - 4):]
        _cache[path] = x / (np.abs(x).max() + 1e-12)
    return _cache[path]


def S(name, rng, k=None, maxlen=None):
    """A take of a prop: round-robin k (mod the count) or a random one. Cut to maxlen seconds (with a short fade)."""
    fs = files(name)
    f = fs[k % len(fs)] if k is not None else fs[rng.integers(len(fs))]
    USED.add(str(Path(f).relative_to(V)).replace("\\", "/"))
    x = load(f).copy()
    if maxlen:
        x = cut(x, maxlen)
    return x


_NOTE = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "G#": 8, "A": 9, "A#": 10, "B": 11}


def midi(n):
    return 12 * (int(n[-1]) + 1) + _NOTE[n[:-1]]


def note(name, want, maxlen=None):
    """A pitched take (glockenspiel, xylophone, chimes): the nearest sampled note, re-pitched to `want` (midi)."""
    import re
    best = None
    for f in files(name):
        m = re.search(r"_([A-G]#?\d)_", Path(f).name)
        if m and (best is None or abs(midi(m.group(1)) - want) < abs(best[0] - want)):
            best = (midi(m.group(1)), f)
    USED.add(str(Path(best[1]).relative_to(V)).replace("\\", "/"))
    x = load(best[1]).copy()
    if maxlen:
        x = cut(x, maxlen)
    return pitch(x, 2 ** ((want - best[0]) / 12))


# ---------------------------------------------------------------- dsp
def pitch(x, r):
    """Varispeed by ratio r (2 = an octave up and half as long), like a tape: the honest way to resize a real prop."""
    if abs(r - 1) < 1e-3:
        return x
    fr = Fraction(r).limit_denominator(97)
    return resample_poly(x, fr.denominator, fr.numerator)


def glide(x, r0, r1):
    """A continuous varispeed from ratio r0 to r1 (one smooth sweep, never stepped)."""
    m = int(len(x) / ((r0 + r1) / 2))
    pos = np.cumsum(np.linspace(r0, r1, m))
    pos = pos[pos < len(x) - 1]
    y = np.interp(pos, np.arange(len(x)), x)
    return lp(y, 15000) if max(r0, r1) > 1.2 else y


def _f(x, kind, f, order=2):
    return sosfilt(butter(order, f, kind, fs=SR, output="sos"), x)


def lp(x, f, o=2):
    return _f(x, "lowpass", f, o)


def hp(x, f, o=2):
    return _f(x, "highpass", f, o)


def bp(x, lo, hi, o=2):
    return _f(x, "bandpass", [lo, min(hi, 20000)], o)


def t(sec):
    return np.arange(int(sec * SR)) / SR


def dec(x, tau, hold=0.0):
    """An exponential decay after `hold` seconds."""
    tt = np.arange(len(x)) / SR
    return x * np.exp(-np.maximum(0, tt - hold) / tau)


def cut(x, sec, fade=0.3):
    n = min(len(x), int(sec * SR))
    y = x[:n].copy()
    f = max(1, int(n * fade))
    y[-f:] *= np.cos(np.linspace(0, np.pi / 2, f)) ** 2
    return y


def sat(x, drive):
    return np.tanh(x * drive) / np.tanh(drive)


def db(g):
    return 10 ** (g / 20)


def norm(x):
    return x / (np.abs(x).max() + 1e-12)


def mix(total, *layers):
    """layers: (signal, start s, gain dB). Each layer is peak-normalized first, so the gains are the recipe."""
    out = np.zeros(int(total * SR))
    for x, st, g in layers:
        i = int(st * SR)
        if i >= len(out):
            continue
        x = norm(x)[: len(out) - i]
        out[i:i + len(x)] += x * db(g)
    return out


def verb(x, room=0.3, wet=0.12, damp=0.6):
    from pedalboard import Reverb
    y = Reverb(room_size=room, damping=damp, wet_level=wet, dry_level=1.0, width=0.0)(
        np.stack([x, x]).astype(np.float32), SR)
    return y.mean(axis=0).astype(np.float64)


def smooth(n, rate, rng, lo=0.0, hi=1.0):
    """A slow random curve (rate = new target points per second)."""
    k = max(2, int(n / SR * rate) + 2)
    pts = rng.uniform(lo, hi, k)
    return lp(np.interp(np.linspace(0, k - 1, n), np.arange(k), pts), max(rate, 1) * 2, 1)


# ---------------------------------------------------------------- shaped noise / modelled sounds
def whoosh(sec, f0, f1, rng, peak=0.5, flutter=0.0, back=0.6):
    """Air past the ear: noise whose bright band climbs f0 -> f1 by `peak` then falls back (a pass-by), swelling to
    the middle. flutter = cloth (fast irregular flapping)."""
    n = int(sec * SR)
    u = np.arange(n) / n
    c = np.where(u < peak, np.log2(f0) + (np.log2(f1) - np.log2(f0)) * (u / peak),
                 np.log2(f1) - (np.log2(f1) - np.log2(f0)) * back * (u - peak) / (1 - peak + 1e-9))
    noise = rng.standard_normal(n)
    x = np.zeros(n)
    for k in range(14):
        fc = 120 * 2 ** (k / 2)
        if fc > 18000:
            break
        x += bp(noise, fc * 2 ** -0.25, fc * 2 ** 0.25) * np.exp(-((np.log2(fc) - c) ** 2) / (2 * 0.6 ** 2))
    env = np.where(u < peak, (u / peak) ** 1.6, ((1 - u) / (1 - peak + 1e-9)) ** 1.3)
    if flutter:
        rate = 22 + 14 * smooth(n, 6, rng)
        ph = 2 * np.pi * np.cumsum(rate) / SR
        env = env * (1 - flutter + flutter * (0.5 + 0.5 * np.sign(np.sin(ph)) * np.abs(np.sin(ph)) ** 0.5))
    return x * env


def scuff(sec, rng, lo=1200, hi=7000, tau=0.02):
    return dec(bp(rng.standard_normal(int(sec * SR)), lo, hi), tau) * np.minimum(1, t(sec) / 0.002)


def crunch(rng, sec=0.18, lo=300, hi=9000, tau=0.035, modes=5):
    """Dented sheet steel: a noise burst through a few random plate resonances plus its own broadband grit."""
    n = int(sec * SR)
    x = rng.standard_normal(n)
    y = bp(x, lo, hi)
    for _ in range(modes):
        f = rng.uniform(350, 3200)
        y += 1.5 * bp(x, f * 0.94, f * 1.06)
    tt = np.arange(n) / SR
    return y * np.exp(-tt / tau) * np.minimum(1, tt / 0.0008)


def heel(rng, sec=0.08, tau=0.012):
    """A rubber sole striking: a short low-mid noise thump (broadband, not a drum tone)."""
    n = int(sec * SR)
    tt = np.arange(n) / SR
    return lp(rng.standard_normal(n), 1600) * np.exp(-tt / tau) * np.minimum(1, tt / 0.0006)


def rattle(sec, rng, density=40, lo=2.0, hi=3.5, src=("brake", "anvil"), tau=None):
    """Scrap shower: many small bits of struck steel landing, thinning out (each a re-pitched, shortened real hit)."""
    out = np.zeros(int(sec * SR) + SR // 4)
    nhit = max(3, int(density * sec))
    tau = tau or sec / 3
    for _ in range(nhit):
        st = min(sec * 0.95, rng.exponential(tau))
        x = S(src[rng.integers(len(src))], rng, maxlen=0.25)
        x = dec(pitch(x, rng.uniform(lo, hi)), rng.uniform(0.008, 0.03))[: int(0.06 * SR)]
        g = db(rng.uniform(-14, 0)) * np.exp(-st / (sec * 0.7))
        i = int(st * SR)
        out[i:i + len(x)] += x * g
    return hp(out[: int(sec * SR)], 700)


def crackle(sec, rng, rate=60, grow=0.0, lo=1800, hi=9000):
    """Sparks: random impulses (heavy-tailed sizes), each a tiny noise burst; `grow` > 0 thickens it over time."""
    n = int(sec * SR)
    out = np.zeros(n)
    tt = 0.0
    while True:
        tt += rng.exponential(1 / (rate * (1 + grow * tt / sec)))
        if tt >= sec:
            break
        L = int(rng.uniform(0.0008, 0.006) * SR)
        b = rng.standard_normal(L) * np.exp(-np.arange(L) / (L / 3)) * min(4, rng.pareto(2.5) + 0.3)
        i = int(tt * SR)
        out[i:i + L] += b[: n - i]
    return bp(out, lo, hi)


def hiss(sec, rng, attack=0.01, tau=0.15, lo=2500, hi=9000):
    """Hydraulic / steam hiss."""
    x = bp(rng.standard_normal(int(sec * SR)), lo, hi)
    tt = t(sec)
    return x * np.minimum(1, tt / attack) * np.exp(-tt / tau)


def bubbles(sec, rng, n=20, f_lo=300, f_hi=1500, tau_spread=None):
    """Physically-modelled bubbles (van den Doel): a sine whose pitch rises as the bubble closes, damped by its size."""
    out = np.zeros(int(sec * SR))
    for _ in range(n):
        f0 = np.exp(rng.uniform(np.log(f_lo), np.log(f_hi)))
        d = 0.13 * f0 + 0.0072 * f0 ** 1.5
        L = int(min(0.25, 6 / d) * SR)
        tt = np.arange(L) / SR
        x = np.sin(2 * np.pi * np.cumsum(f0 * (1 + 0.1 * d * tt)) / SR) * np.exp(-d * tt)
        st = rng.exponential(tau_spread or sec / 3)
        i = int(min(st, sec * 0.9) * SR)
        x = x[: len(out) - i]
        out[i:i + len(x)] += x * rng.uniform(0.2, 1) * (f_lo / f0) ** 0.3
    return out


def splash(rng, size=1.0, sec=1.2):
    """Water hit: a broadband slap, the sheet of spray (bright noise, fast decay), a low gulp, then bubbles."""
    n = int(sec * SR)
    tt = t(sec)
    slap = bp(rng.standard_normal(n), 600, 9000) * np.exp(-tt / (0.06 * size)) * np.minimum(1, tt / 0.003)
    spray = hp(rng.standard_normal(n), 2500) * np.exp(-tt / (0.25 * size)) * np.minimum(1, tt / 0.02)
    gulp = lp(S("bd", rng), 400)[:n]
    return mix(sec, (slap, 0, 0), (spray, 0.01, -5), (gulp, 0, -6 + 2 * size),
               (bubbles(sec, rng, int(25 * size), 250, 1800), 0.04, -8))


def squelch(rng, sec=0.35):
    """A wet banana squish: a falling resonant band on noise, a soft low thump, a few small bubbles."""
    n = int(sec * SR)
    noise = rng.standard_normal(n)
    out = np.zeros(n)
    blk = 256
    f = np.geomspace(rng.uniform(1800, 2600), rng.uniform(250, 400), n // blk + 1)
    for b in range(0, n, blk):
        out[b:b + blk] = bp(noise[max(0, b - 512):b + blk], f[b // blk] * 0.7, f[b // blk] * 1.4)[-len(noise[b:b + blk]):]
    out *= np.exp(-t(sec) / 0.09) * np.minimum(1, t(sec) / 0.004)
    thump = lp(S("tom", rng), 300)[:n]
    return mix(sec, (out, 0, 0), (thump, 0, -8), (bubbles(sec, rng, 5, 500, 1400, 0.05), 0.02, -14))


def zap(rng, sec=0.5, a=0.65, stages=60, repeats=3, gap=0.03):
    """A 'slinky' laser: clicks through a chain of all-pass filters (the dispersion of a struck spring or guy-wire)."""
    n = int(sec * SR)
    x = np.zeros(n)
    for k in range(repeats):
        x[int(k * gap * SR * rng.uniform(0.8, 1.2))] += 0.7 ** k
    for _ in range(stages):
        x = lfilter([a, 1], [1, a], x)
    return hp(x, 200)


def wind(sec, rng, gusts=1.5, lo=150, hi=2500, howl=True):
    """A gusting wind / tornado: noise through slowly moving bands, gust swells, and a low whistling howl from the
    hand siren slowed right down."""
    n = int(sec * SR)
    noise = rng.standard_normal(n)
    x = np.zeros(n)
    for k in range(8):
        fc = lo * (hi / lo) ** (k / 7)
        x += bp(noise, fc * 0.8, fc * 1.25) * (0.3 + smooth(n, gusts * 2, rng))
    x *= 0.4 + smooth(n, gusts, rng, 0.2, 1.0)
    x = norm(x) + 0.6 * norm(lp(noise[::-1].copy(), 90, 4) * (0.3 + smooth(n, gusts, rng)))
    if howl:
        h = S("siren", rng)
        h = glide(h, 0.32, 0.26)
        h = np.tile(h, 1 + n // max(1, len(h)))[:n]
        x = norm(x) + 0.18 * norm(lp(h, 1500))
    return x


def boom(rng, size=1.0, sec=2.0):
    """A cartoon blast: drum body, a long rumbling noise burst, a gong bloom, debris."""
    n = int(sec * SR)
    tt = t(sec)
    burst = lp(rng.standard_normal(n), 2500) * np.exp(-tt / (0.35 * size)) * np.minimum(1, tt / 0.004)
    rumble = lp(rng.standard_normal(n), 140, 4) * np.exp(-tt / (0.7 * size))
    return sat(mix(sec, (pitch(S("timp", rng), 0.6), 0, 0), (pitch(S("bd", rng), 0.75), 0, -1),
                   (burst, 0, -3), (rumble, 0, -2), (cut(pitch(S("gong", rng), 0.5), 1.6), 0.02, -12),
                   (rattle(1.2, rng, 25, 1.2, 2.4), 0.08, -12)), 1.8)


def rock_knock(rng):
    """A boulder landing: a dull wood knock pitched way down, a muffled drum body, grit."""
    return mix(0.6, (lp(pitch(S("wood", rng), rng.uniform(0.3, 0.4)), 2500), 0, -2),
               (lp(pitch(S("timp", rng), rng.uniform(1.1, 1.4)), 600), 0, 0),
               (dec(bp(rng.standard_normal(int(0.6 * SR)), 800, 5000), 0.06), 0, -12))


def shatter(rng, sec=1.4):
    """Ice breaking: a bright cymbal crack, triangle and glassy pings, brake-drum chips, a crackle tail."""
    pings = np.zeros(int(sec * SR))
    for _ in range(14):
        p = S("tri", rng, maxlen=0.5)
        p = dec(pitch(p, rng.uniform(0.9, 1.6)), rng.uniform(0.05, 0.2))
        i = int(rng.exponential(0.12) * SR)
        p = p[: len(pings) - i]
        pings[i:i + len(p)] += p * rng.uniform(0.2, 1)
    return mix(sec, (cut(pitch(S("crash", rng), 1.4), 0.5), 0, -2), (pings, 0.005, -11),
               (rattle(0.6, rng, 40, 3.0, 4.5), 0, -8), (crackle(sec, rng, 90, 0, 3000, 12000) *
                                                           np.exp(-t(sec) / 0.5), 0.05, -12))


def punch_hit(rng, v, size):
    """A gloved fist on Scrapjaw's plating: skin slap (claps) + body thump (bass drum) + the struck plate (brake drum /
    anvil), bigger and lower with size; a rattle of loose scrap from the cross up; a slapstick crack on the hook up."""
    L = [0.32, 0.42, 0.55, 0.95][size]
    metal = S("brake" if size < 2 else "anvil", rng, k=v)
    metal = dec(pitch(metal, rng.uniform(1.45, 1.6) - 0.22 * size), 0.05 + 0.05 * size)
    layers = [(pitch(S("claps", rng, k=v), rng.uniform(0.85, 1.0) - 0.07 * size), 0, 0),
              (lp(pitch(S("bd", rng, k=v + 3), 1.9 - 0.3 * size), 1200), 0.003, -6 + 1.5 * size),
              (metal, 0.0, -9 + 1.5 * size), (crunch(rng, 0.1 + 0.05 * size, tau=0.02 + 0.01 * size), 0, -7 + size),
              (scuff(0.012, rng, 2500, 12000, 0.003), 0, -8)]
    if size >= 1:
        layers.append((rattle(0.18 + 0.18 * size, rng, 30 + 10 * size, 2.2, 3.8), 0.03, -20 + 2 * size))
    if size >= 2:
        layers.append((pitch(S("slap", rng, k=v), rng.uniform(0.9, 1.1)), 0, -7))
    if size == 3:
        layers += [(pitch(S("timp", rng, k=v), 0.85), 0, -2), (cut(pitch(S("crash", rng, k=v), 1.15), 0.8), 0.01, -11)]
    y = sat(mix(L, *layers), 1.02 + 0.1 * size)
    return verb(y, 0.25, 0.06 + 0.03 * size) if size >= 2 else y


# ---------------------------------------------------------------- recipes: each (rng, v) -> mono signal
def r_footstep(rng, v):
    return mix(0.22, (heel(rng), 0, 0), (heel(rng, 0.05, 0.006), 0.004, -6),
               (dec(hp(pitch(S("brake", rng, k=v), rng.uniform(2.6, 3.6)), 1500), 0.02), 0.003, -20),
               (scuff(0.08, rng), rng.uniform(0.0, 0.015), -9))


def r_jump(rng, v):
    return mix(0.36, (scuff(0.06, rng, 1000, 6000, 0.015), 0, -4),
               (dec(hp(pitch(S("brake", rng, k=v), rng.uniform(2.2, 2.8)), 1200), 0.03), 0, -14),
               (whoosh(0.3, 350, rng.uniform(2200, 3200), rng, 0.35, 0.35), 0.01, 0))


def r_doublejump(rng, v):
    flap = whoosh(0.14, 400, 2500, rng, 0.25, 0.8)
    return mix(0.45, (flap, 0, -1), (whoosh(0.36, 500, rng.uniform(3000, 4200), rng, 0.4, 0.2), 0.02, 0),
               (cut(pitch(S("flex_slap", rng, k=v), rng.uniform(1.4, 1.7)), 0.3), 0, -13))


def r_land(rng, v):
    return mix(0.42, (heel(rng, 0.12, 0.02), 0, 0), (lp(pitch(S("bd", rng, k=v), rng.uniform(1.25, 1.5)), 500), 0.002, -10),
               (crunch(rng, 0.12, 400, 8000, 0.02), 0, -10),
               (dec(pitch(S("brake", rng, k=v + 1), rng.uniform(1.3, 1.7)), 0.05), 0.002, -16),
               (scuff(0.1, rng, 800, 5000, 0.03), 0.004, -14), (rattle(0.2, rng, 25), 0.02, -22))


def r_dash(rng, v):
    return mix(0.46, (scuff(0.07, rng, 2000, 7000, 0.025), 0, -6),
               (whoosh(0.42, 300, rng.uniform(2600, 3800), rng, 0.3, 0.3, 0.8), 0.0, 0),
               (whoosh(0.12, 600, 3000, rng, 0.3, 0.9), 0.3, -10))


def r_swing(rng, v):
    return whoosh(rng.uniform(0.2, 0.26), 450, rng.uniform(3500, 5000), rng, 0.45, 0.2, 0.7)


def r_jab(rng, v):
    return punch_hit(rng, v, 0)


def r_cross(rng, v):
    return punch_hit(rng, v, 1)


def r_hook(rng, v):
    return punch_hit(rng, v, 2)


def r_finisher(rng, v):
    return punch_hit(rng, v, 3)


def r_pound(rng, v):
    tt = t(0.9)
    dust = lp(rng.standard_normal(len(tt)), 900) * np.exp(-tt / 0.25)
    y = mix(0.95, (pitch(S("timp", rng, k=4 * v + 1), rng.uniform(0.85, 1.0)), 0, -2), (pitch(S("bd", rng, k=v), 0.8), 0, -2),
            (dec(pitch(S("anvil", rng, k=v), rng.uniform(0.55, 0.65)), 0.2), 0.002, -13),
            (dec(pitch(S("brake", rng, k=v), 0.8), 0.15), 0.001, -15), (S("slap", rng, k=v), 0, -3),
            (rattle(0.6, rng, 40, 1.8, 3.2), 0.03, -14), (dust, 0.01, -18), (crunch(rng, 0.3, tau=0.06), 0, 0))
    return verb(sat(y, 1.1), 0.35, 0.08)


def r_slamthud(rng, v):
    tt = t(0.8)
    dust = lp(rng.standard_normal(len(tt)), 700) * np.exp(-tt / 0.2)
    return verb(sat(mix(0.8, (pitch(S("bd", rng, k=v), rng.uniform(0.75, 0.9)), 0, 0),
                        (pitch(S("timp", rng, k=v + 2), 1.1), 0, -7), (lp(S("tom", rng, k=v), 900), 0, -6),
                        (dec(pitch(S("brake_yarn", rng, k=v), 0.7), 0.1), 0.002, -19), (dust, 0.01, -10),
                        (crunch(rng, 0.25, 200, 10000, 0.05, 3), 0, -3), (hp(dust, 2500), 0.01, -16)), 1.1),
                0.3, 0.07)


def r_knockdown(rng, v):
    return verb(sat(mix(0.75, (pitch(S("claps", rng, k=v), 0.8), 0, 0), (lp(pitch(S("bd", rng, k=v), 1.2), 900), 0.003, -4),
                        (S("slap", rng, k=v), 0, -6), (dec(pitch(S("brake", rng, k=v), 1.1), 0.08), 0.002, -12),
                        (cut(pitch(S("vibraslap", rng, k=v), rng.uniform(1.1, 1.3)), 0.55), 0.08, -14)), 1.05), 0.25, 0.05)


def r_hurt(rng, v):
    """Scrapjaw takes a hit (the Hurt slot plays on BossHit): a clang into the plating, a groan of bent steel."""
    groan = cut(glide(S("brake_bow", rng, k=v), 0.55, 0.42), 0.5, 0.6)
    return verb(sat(mix(0.85, (dec(pitch(S("anvil", rng, k=v), rng.uniform(0.68, 0.78)), 0.1), 0, -20),
                        (crunch(rng, 0.35, 250, 9000, 0.07, 6), 0, 0),
                        (dec(pitch(S("brake", rng, k=v + 2), rng.uniform(0.85, 1.0)), 0.15), 0.001, -4),
                        (lp(pitch(S("bd", rng, k=v), 1.1), 1000), 0, 0), (rattle(0.5, rng, 35, 1.8, 3.0), 0.04, -14),
                        (groan, 0.06, -20)), 1.0), 0.35, 0.08)


def r_out(rng, v):
    """Your KO: you fly off on a falling toy-train whistle (the cartoon fall), cloth flapping, a far-off poof."""
    w = pitch(S("train_fall", rng), [1.0, 1.08, 0.94][v % 3])
    L = len(w) / SR
    layers = [(w, 0, 0), (whoosh(L, 1800, 500, rng, 0.15, 0.6, 0.0), 0.0, -9),
              (lp(pitch(S("bd", rng, k=v), 1.4), 300), L * 0.92, -14)]
    if v % 3 != 1:
        layers.append((pitch(S("claps", rng, k=v), 0.75), 0, -10))
    if v % 3 == 2:
        layers.append((cut(pitch(S("vibraslap", rng, k=v), 1.2), 0.4), 0.02, -16))
    return verb(mix(L + 0.4, *layers), 0.4, 0.1)


def r_revive(rng, v):
    roots = [72, 74, 70][v % 3]
    arp = [(note("glock", roots + s, 0.8), 0.04 + 0.07 * i, -2 - i) for i, s in enumerate([0, 4, 7, 12])]
    pop = mix(0.15, (pitch(S("claps", rng, k=v), 2.2), 0, 0), (scuff(0.05, rng, 2000, 9000, 0.01), 0, -6))
    return verb(mix(1.1, (whoosh(0.5, 300, 4000, rng, 0.85, 0.1, 0.2), 0, -4), *arp, (pop, 0.36, -3),
                    (cut(S("tri", rng, k=v), 0.7), 0.3, -10)), 0.45, 0.12)


def r_stomp(rng, v):
    y = mix(1.2, (pitch(S("timp", rng, k=v), rng.uniform(0.6, 0.7)), 0, 0), (pitch(S("bd", rng, k=v), 0.6), 0, -2),
            (dec(pitch(S("brake", rng, k=v), rng.uniform(0.45, 0.55)), 0.3), 0.002, -11),
            (dec(pitch(S("anvil", rng, k=v), 0.4), 0.3), 0.003, -16), (hiss(0.4, rng), 0.06, -16),
            (crunch(rng, 0.45, 150, 7000, 0.09, 6), 0, -2), (rattle(0.6, rng, 30, 1.4, 2.6), 0.04, -12))
    return verb(sat(y, 1.15), 0.5, 0.1)


def r_quake(rng, v):
    tt = t(1.8)
    rumble = lp(rng.standard_normal(len(tt)), 120, 4) * np.exp(-tt / 0.6)
    y = mix(1.9, (r_stomp(rng, v), 0, 0), (cut(pitch(S("gong", rng, k=v), 0.45), 1.5), 0.01, -8),
            (rumble, 0, -5), (rattle(1.1, rng, 30, 1.2, 2.6), 0.08, -11),
            (cut(pitch(S("crash", rng, k=v), 0.7), 1.2), 0.02, -12), (crunch(rng, 0.6, 150, 9000, 0.12, 4), 0, -4))
    return y


def r_telegraph(rng, v):
    whine = cut(glide(S("brake_bow", rng, k=v), 0.7, 1.25), 0.9, 0.3)
    return mix(1.0, (pitch(S("ratchet", rng, k=v), rng.uniform(0.7, 0.85)), 0, 0), (whine, 0.05, -17),
               (hiss(0.9, rng, 0.5, 0.6, 1500, 7000), 0.05, -9), (hiss(0.3, rng, 0.05, 0.12), 0.65, -12))


def r_crackle(rng, v):
    whine = cut(glide(S("brake_bow", rng, k=v), 0.7, 1.5), 0.9, 0.25)
    return mix(0.9, (crackle(0.9, rng, 90, 3.0), 0, 0), (whine, 0, -22), (hiss(0.9, rng, 0.6, 0.5, 3000, 12000), 0, -12))


def r_laser(rng, v):
    z1 = zap(rng, 0.5, rng.uniform(0.6, 0.7))
    z2 = pitch(zap(rng, 0.5, rng.uniform(0.55, 0.65), 50, 2), 0.6)
    sizzle = cut(pitch(S("brake_bow", rng, k=v), 1.5), 0.6, 0.5)
    return verb(mix(1.0, (sat(z1, 2.5), 0, -8), (sat(z2, 2.0), 0.005, -12), (sizzle, 0, -18),
                    (hiss(0.5, rng, 0.003, 0.15, 2000, 12000), 0, -4), (crackle(0.6, rng, 160), 0.02, 0),
                    (lp(pitch(S("bd", rng, k=v), 0.7), 400), 0, -6), (crunch(rng, 0.12, 1000, 12000, 0.03), 0, -6),
                    (dec(hp(rng.standard_normal(SR), 2500), 0.12)[: SR // 2], 0, -6)), 0.35, 0.1)


def r_roar(rng, v):
    """Scrapjaw's roar: a machine, not a monster: a slowed, overdriven didgeridoo bark (the throat), the hand siren
    dragged down (the howl of the motor), bent-steel groan, a gong scrape, a hydraulic sigh at the end."""
    throat = sat(pitch(S("didg", rng, k=v), rng.uniform(0.5, 0.58)), 3.0)
    howl = cut(glide(S("siren", rng, k=v), 0.45, 0.3), 1.8, 0.4)
    groan = cut(glide(S("brake_bow", rng, k=v), 0.5, 0.38), 1.6, 0.5)
    L = 2.2
    y = mix(L, (throat, 0.05, 0), (howl, 0.08, -7), (groan, 0.02, -6), (cut(pitch(S("gong_scrape", rng), 0.6), 1.8), 0.1, -10),
            (hiss(0.6, rng, 0.1, 0.3), 1.5, -12), (r_slamthud(rng, v), 0, -4),
            (lp(rng.standard_normal(int(L * SR)), 90, 4) * np.sin(np.pi * t(L) / L) ** 0.7, 0, -4),
            (pitch(S("timp", rng, k=v), 0.5), 0.05, -5))
    return verb(lp(y, 9000), 0.55, 0.12)


def r_siren(rng, v):
    s = cut(S("siren", rng, k=v), 2.3, 0.25)
    bell = dec(pitch(S("brake", rng, k=v), 1.25), 0.4)
    return verb(mix(2.4, (bell, 0, -4), (bell, 0.16, -7), (s, 0.02, 0)), 0.45, 0.1)


def r_merge(rng, v):
    """MERGE!: two whooshes rush in and a reverse cymbal swells for 0.45 s, then the SLAM (timpani, drum, slapstick,
    anvil, a cymbal crash) with a toy-train toot on top."""
    swell = norm(pitch(S("crash", rng, k=v), 1.1)[: int(0.45 * SR)][::-1]) * np.linspace(0.2, 1, int(0.45 * SR)) ** 2
    hit = 0.45
    y = mix(1.9, (swell, 0, -6), (whoosh(0.45, 300, 3500, rng, 0.95, 0.4, 0.0), 0, -6),
            (whoosh(0.4, 250, 2500, rng, 0.95, 0.4, 0.0), 0.05, -9),
            (pitch(S("timp", rng, k=v), 0.8), hit, 0), (pitch(S("bd", rng, k=v), 0.8), hit, -1),
            (S("slap", rng, k=v), hit, -5), (dec(pitch(S("anvil", rng, k=v), 0.8), 0.3), hit, -8),
            (cut(S("crash", rng, k=v + 1), 1.3), hit + 0.005, -6), (rattle(0.6, rng, 30, 1.6, 3), hit + 0.03, -14),
            (cut(pitch(S("train_short", rng, k=v), [1.0, 1.06, 0.94][v % 3]), 0.6), hit + 0.04, -9))
    return verb(sat(y, 1.3), 0.4, 0.1)


def r_rocknado(rng, v):
    L = 2.6
    y = [(wind(L, rng), 0, -2), (cut(pitch(S("guiro", rng, k=v), 0.4), 2.0), 0.2, -9)]
    for i, st in enumerate([0.7, 1.15, 1.6, 2.0][: 3 + v % 2]):
        y.append((rock_knock(rng), st + rng.uniform(-0.05, 0.05), -1 - 2 * i))
    return verb(mix(L, *y), 0.4, 0.08)


def r_bananado(rng, v):
    L = 2.6
    y = [(wind(L, rng), 0, -3), (cut(pitch(S("flex", rng, k=v), rng.uniform(0.9, 1.1)), 1.6), 0.15, -7)]
    for i in range(4):
        y.append((squelch(rng), 0.5 + 0.45 * i + rng.uniform(-0.08, 0.08), -2 - i))
    return mix(L, *y)


def r_bananafall(rng, v):
    w = cut(pitch(S("train_fall", rng), 1.25 + 0.08 * v), 1.0, 0.15)
    hit = len(w) / SR
    tt = t(1.4)
    roll = lp(rng.standard_normal(len(tt)), 220) * (0.6 + 0.4 * np.sin(2 * np.pi * 5 * tt) ** 2) * np.exp(-tt / 0.7)
    return verb(mix(hit + 1.5, (w, 0, -3), (whoosh(hit, 2000, 400, rng, 0.1, 0, 0), 0, -10),
                    (rock_knock(rng), hit, 0), (pitch(S("timp", rng, k=v), 0.7), hit, -2), (squelch(rng), hit + 0.02, -3),
                    (roll, hit + 0.1, -8), (cut(pitch(S("guiro", rng, k=v), 0.3), 1.2), hit + 0.1, -12)), 0.4, 0.08)


def r_frostfall(rng, v):
    hit = 0.75
    return verb(mix(2.4, (whoosh(hit, 3500, 500, rng, 0.05, 0, 0), 0, -6),
                    (cut(glide(S("brake_bow", rng, k=v), 1.6, 1.0), hit, 0.3), 0, -12),
                    (shatter(rng), hit, 0), (lp(pitch(S("bd", rng, k=v), 0.9), 600), hit, -3),
                    (crackle(1.3, rng, 40, -0.5, 3000, 12000), hit + 0.4, -14)), 0.5, 0.12)


def r_tidalfall(rng, v):
    L = 2.6
    tt = t(L)
    roar = lp(rng.standard_normal(len(tt)), 2200) * np.minimum(1, tt / 0.4) * np.exp(-np.maximum(0, tt - 1.6) / 0.4)
    return verb(mix(L, (roar, 0, -6), (cut(S("ocean", rng, k=v), L, 0.3), 0, -4), (splash(rng, 1.4, 1.6), 0.55, 0),
                    (lp(rng.standard_normal(int(L * SR)), 100, 4) * np.minimum(1, t(L) / 0.5) * np.exp(-t(L) / 1.2), 0, -3),
                    (pitch(S("bd", rng, k=v), 0.5), 0.55, -4),
                    (bubbles(1.6, rng, 30, 200, 1200), 0.9, -10)), 0.45, 0.1)


def r_bombnado(rng, v):
    L = 3.0
    hit = 1.2
    fuse = crackle(hit, rng, 400, 0, 2500, 10000) * np.linspace(0.6, 1, int(hit * SR))
    return mix(L, (wind(L, rng), 0, -5), (fuse, 0, -10), (boom(rng, 1.2, 1.8), hit, 0))


def r_uitick(rng, v):
    return mix(0.11, (dec(hp(pitch(S("wood", rng, k=v), rng.uniform(1.4, 1.8)), 400), 0.018), 0, 0),
               (scuff(0.012, rng, 2500, 12000, 0.003), 0, -8))


def r_uiopen(rng, v):
    up = [(79, 84), (77, 84), (79, 86), (76, 83)][v % 4]
    return mix(0.36, (whoosh(0.09, 600, 5000, rng, 0.8, 0.6, 0.2), 0, -10),
                (hp(pitch(S("wood", rng, k=v), 1.2), 300), 0, -2),
                (note("xylo", up[0], 0.25), 0.01, -3), (note("xylo", up[1], 0.3), 0.065, -1))


def r_uiback(rng, v):
    dn = [(84, 79), (84, 77), (86, 79), (83, 76)][v % 4]
    return mix(0.32, (whoosh(0.08, 4000, 700, rng, 0.2, 0.6, 0.2), 0, -12), (hp(S("wood", rng, k=v), 250), 0, -2),
               (note("xylo", dn[0], 0.25), 0.01, -3), (note("xylo", dn[1], 0.25), 0.065, -3))


def r_pop(rng, v):
    """A cork / cheek pop: the air release (a damped resonance falling in pitch) on a bright skin snap."""
    n = int(0.12 * SR)
    tt = np.arange(n) / SR
    f = rng.uniform(700, 950) * np.exp(-tt / 0.03) + 380
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / 0.018) * np.minimum(1, tt / 0.0015)
    return mix(0.15, (pitch(S("claps", rng, k=v), rng.uniform(2.0, 2.6)), 0, -2), (body, 0.001, 0),
               (scuff(0.02, rng, 3000, 12000, 0.004), 0, -10))


def r_sticker(rng, v):
    n = int(0.09 * SR)
    peel = hp(rng.standard_normal(n), 1800) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * rng.uniform(140, 220) *
                                                                         np.arange(n) / SR))) * np.linspace(0.3, 1, n)
    hit = 0.085
    return mix(0.3, (peel, 0, -10), (pitch(S("claps", rng, k=v), rng.uniform(1.1, 1.3)), hit, 0),
               (lp(pitch(S("bd", rng, k=v), 2.0), 800), hit, -5), (r_pop(rng, v), hit + 0.005, -8))


def r_orb(rng, v):
    two = [(88, 95), (86, 93), (89, 96), (84, 91)][v % 4]
    return verb(mix(0.65, (note("glock", two[0], 0.4), 0, -1), (note("glock", two[1], 0.55), 0.07, 0),
                    (cut(S("tri", rng, k=v), 0.5), 0.07, -12),
                    (hp(rng.standard_normal(int(0.25 * SR)), 7000) * np.exp(-t(0.25) / 0.08), 0.05, -18)), 0.3, 0.1)


def r_runnerding(rng, v):
    return verb(mix(0.6, (note("glock", [91, 93, 89][v % 3], 0.55), 0, 0), (cut(S("tri", rng, k=v), 0.5), 0, -9)), 0.3, 0.08)


def r_buy(rng, v):
    two = [(88, 95), (86, 93), (89, 96)][v % 3]
    return verb(mix(0.85, (cut(pitch(S("ratchet_fast", rng, k=v), 1.6), 0.18), 0, -6),
                    (dec(pitch(S("cowbell", rng, k=v), 1.5), 0.08), 0.15, -6),
                    (note("glock", two[0], 0.6), 0.17, 0), (note("glock", two[1], 0.6), 0.23, 0)), 0.3, 0.1)


def r_testerhit(rng, v):
    return verb(sat(mix(0.6, (S("slap", rng, k=v), 0, 0), (pitch(S("bd", rng, k=v + 4), 1.0), 0.003, -3),
                        (lp(pitch(S("wood", rng, k=v), 0.55), 3000), 0, -10), (crunch(rng, 0.1, 300, 9000, 0.02, 2), 0, -6), (pitch(S("claps", rng, k=v), 0.7), 0.001, -8)),
                    1.05), 0.35, 0.07)


def r_testerrise(rng, v):
    return cut(pitch(S("ratchet_fast", rng, k=v), [1.2, 1.35, 1.1][v % 3]), 0.8, 0.15)


def r_testerbell(rng, v):
    return verb(mix(2.2, (cut(note("chimes", [79, 81, 77][v % 3]), 2.1, 0.4), 0, 0),
                    (dec(pitch(S("anvil", rng, k=v), 1.4), 0.5), 0, -6), (note("glock", [91, 93, 89][v % 3], 1.0), 0.0, -8)),
                0.5, 0.12)


def r_testerfail(rng, v):
    w = cut(pitch(S("train_fall", rng), 1.6 + 0.1 * v), 0.7, 0.2)
    return mix(1.0, (lp(pitch(S("wood", rng, k=v), 0.6), 3000), 0, -3), (w, 0.03, -5),
               (lp(pitch(S("wood", rng, k=v + 1), 0.5), 2500), 0.78, -6), (lp(S("tom", rng, k=v), 600), 0.78, -8))


# ---------------------------------------------------------------- the catalogue
# key, slot it replaces (None = a NEW slot the game must add), where you hear it, recipe, variants, family, kind,
# LUFS-M target, layers (what is in it)
F = {"ui": -22, "ui_big": -19, "step": -27, "move": -21, "punch": -15, "big": -12, "boss": -11, "alarm": -13,
     "merge": -10, "pickup": -18, "tester": -15}
K = [
    # most-heard first (the brief's order)
    ("PunchJab", None, "the 1st punch of the combo landing on the mech or the pilot", r_jab, 5, "punch", "hit", -18.0,
     "claps (skin) + bass drum (body) + brake drum (plate)"),
    ("PunchCross", None, "the 2nd punch landing", r_cross, 5, "punch", "hit", -17.0, "jab + a loose-scrap rattle"),
    ("PunchHook", None, "the 3rd punch landing", r_hook, 4, "punch", "hit", -16.5,
     "claps + bass drum + anvil + slapstick crack + rattle + room"),
    ("PunchFinisher", None, "the combo finisher", r_finisher, 3, "punch", "hit", -15.5,
     "hook + timpani + a short cymbal crash + more rattle"),
    ("PunchSwing", "Whoosh (RunnerMelee press, pitch 1.3)", "every punch press, hit or miss (the miss whoosh)", r_swing, 5,
     "move", "air", -22.0, "shaped air, sleeve flutter"),
    ("Jump", "Jump", "every jump; jump pads", r_jump, 5, "move", "air", -21.0,
     "sneaker push scuff + deck-plate flex (brake drum) + cloth whoosh up"),
    ("DoubleJump", "DoubleJump", "the air jump", r_doublejump, 4, "move", "air", -20.0,
     "cloth flap + air whoosh + a little flexatone spring"),
    ("Dash", "Dash", "every dash (and Slide, its alias)", r_dash, 4, "move", "air", -19.0,
     "sneaker skid + fast cloth pass-by + flap"),
    ("Land", "Land", "landing from a jump / fall recover / merge reveal", r_land, 4, "move", "hit", -21.5,
     "bass drum thud + deck plate + scuff + a little rattle"),
    ("Footstep", "Footstep", "every runner step on the diamond-plate deck", r_footstep, 5, "step", "hit", -27.0,
     "rubber heel thud (bass drum) + plate tick (brake drum) + grit scuff"),
    ("PoundHit", "PoundHit", "ground pound / counted pound / the boss pound; strength-tester pad", r_pound, 4, "big", "hit",
     -13.5, "timpani + bass drum + anvil + brake drum + slapstick + scrap rattle + dust"),
    ("SlamThud", "SlamThud", "heavy body or object onto the deck (grab, merge land, results land/stamp)", r_slamthud, 3,
     "big", "hit", -14.0, "bass drum + timpani + tom + yarn-mallet brake drum + dust"),
    ("Hurt", "Hurt", "Scrapjaw takes a hit (BossHit)", r_hurt, 4, "big", "hit", -12.5,
     "anvil + brake drum clang + bass drum + rattle + bowed-steel groan"),
    ("Knockdown", "Knockdown", "a runner knocked down by the boss", r_knockdown, 4, "punch", "hit", -15.0,
     "claps + bass drum + slapstick + brake drum + a vibraslap rattle"),
    ("Out", "Out", "your own KO (you fly off)", r_out, 3, "big", "tonal", -14.0,
     "falling toy-train whistle + flapping air + a far-off poof"),
    ("ReviveUp", "ReviveUp", "revive (and UiUnlock, its alias)", r_revive, 3, "pickup", "tonal", -16.0,
     "glockenspiel arpeggio + rising air + a pop + triangle"),
    ("UiTick", "UiTick", "every tap, card flip, chip, nav (CardFlip alias)", r_uitick, 5, "ui", "hit", -22.0,
     "woodblock + a card tick"),
    ("UiOpen", "UiOpen", "menu / shop / queue open", r_uiopen, 4, "ui_big", "tonal", -20.0,
     "card fwip + woodblock + two xylophone notes up"),
    ("UiBack", "UiBack", "back / cancel / skip", r_uiback, 4, "ui_big", "tonal", -20.0,
     "card fwip + woodblock + two xylophone notes down"),
    ("Pop", "Pop", "small pops: checkpoint, lid bounce, crown, orb pop (Emote alias)", r_pop, 5, "ui_big", "hit", -19.0,
     "cheek pop (damped falling resonance) + skin snap"),
    ("StickerPop", None, "the results card sticker slapping on", r_sticker, 4, "ui_big", "hit", -18.0,
     "sticker peel + palm slap + drum + pop"),
    ("OrbPick", "OrbPick", "pickups, dodge XP, shop buy", r_orb, 4, "pickup", "tonal", -18.0,
     "two glockenspiel notes + triangle + air"),
    ("RunnerDing", "RunnerDing", "the runner orb ding", r_runnerding, 3, "pickup", "tonal", -19.0, "glockenspiel + triangle"),
    ("UiBuy", "UiBuy (alias of OrbPick today)", "a purchase confirm (ka-ching)", r_buy, 3, "pickup", "tonal", -17.0,
     "ratchet (the cash drawer) + cowbell + two glockenspiel notes"),
    ("Stomp", "Stomp", "Scrapjaw's footsteps, banana-rain thumps", r_stomp, 4, "boss", "hit", -14.0,
     "timpani + bass drum + brake drum + anvil, all pitched down + hydraulic hiss + rattle + yard"),
    ("Quake", "Quake", "the boss slam, shockwave, quake, disaster impact", r_quake, 3, "boss", "hit", -11.0,
     "stomp + gong + sub rumble + debris + cymbal"),
    ("Telegraph", "Telegraph", "boss wind-up, ability telegraphs, disaster warn", r_telegraph, 3, "alarm", "air", -17.0,
     "ratchet crank (winding up) + rising bowed-steel whine + hiss"),
    ("Crackle", "Crackle", "eye-laser charge; boss defeat sparks", r_crackle, 3, "alarm", "air", -18.0,
     "sparks (thickening) + rising bowed-steel whine"),
    ("Lightning", "Lightning", "the eye laser firing; lightning event", r_laser, 4, "boss", "hit", -13.5,
     "two 'slinky' spring zaps + bowed-steel sizzle + sparks + drum thump + air crack"),
    ("Roar", "Roar", "Scrapjaw's roar (intro, phase rise, victory)", r_roar, 3, "boss", "tonal", -11.0,
     "overdriven slowed didgeridoo + slowed hand siren + bowed-steel groan + gong scrape + hiss + slam"),
    ("Siren", "Siren", "disaster alarm, phase, enrage, sudden death", r_siren, 4, "alarm", "tonal", -14.0,
     "a real hand siren + two brake-drum bell clangs"),
    ("Merge", "Go (Merge row today)", "MERGE! (hit lands at 0.45 s)", r_merge, 3, "merge", "tonal", -10.0,
     "reverse cymbal + two whooshes in, then timpani + drum + slapstick + anvil + crash + toy-train toot"),
    ("MergeRockNado", None, "ROCK-NADO", r_rocknado, 2, "merge", "air", -11.0,
     "gusting wind + siren howl + guiro rock grind + boulder knocks"),
    ("MergeBananaNado", None, "BANANA-NADO", r_bananado, 2, "merge", "air", -11.0, "wind + flexatone wobble + banana squelches"),
    ("MergeBananaFall", None, "BANANA-FALL", r_bananafall, 2, "merge", "tonal", -11.0,
     "falling whistle + boulder impact + squelch + rolling rumble"),
    ("MergeFrostFall", None, "FROST-FALL", r_frostfall, 2, "merge", "air", -11.0,
     "falling air + bowed-steel ice whine + shatter (cymbal, triangles, chips) + crackle"),
    ("MergeTidalFall", None, "TIDAL-FALL", r_tidalfall, 2, "merge", "air", -11.0,
     "water roar + ocean drum + big splash + modelled bubbles"),
    ("MergeBombNado", None, "BOMB-NADO", r_bombnado, 2, "merge", "air", -11.0, "wind + fuse sparks + blast (drums, noise, gong, debris)"),
    ("TesterHit", None, "strength tester: the mallet on the pad", r_testerhit, 3, "tester", "hit", -14.5,
     "slapstick + bass drum + woodblock + tom"),
    ("TesterRise", None, "strength tester: the puck climbing", r_testerrise, 3, "tester", "air", -17.0, "ratchet"),
    ("TesterBell", None, "strength tester: the bell", r_testerbell, 3, "tester", "tonal", -14.0, "tubular bell + anvil + glockenspiel"),
    ("TesterFail", None, "strength tester: the puck falls back", r_testerfail, 2, "tester", "tonal", -17.0,
     "wood clunk + falling whistle + clunk"),
]
LEAD_OK = {"Merge": 0.5, "StickerPop": 0.09}  # sounds whose hit is not at 0 on purpose


# ---------------------------------------------------------------- measuring
def _meter():
    import pyloudnorm as pyln
    return pyln.Meter(SR, block_size=0.4)


def lufs_m_max(y, meter=None):
    meter = meter or _meter()
    w, hop = int(0.4 * SR), int(0.05 * SR)
    x = np.pad(y, (0, max(0, w - len(y)) + hop))
    best = -120.0
    for i in range(0, max(1, len(x) - w + 1), hop):
        with np.errstate(divide="ignore"):
            v = meter.integrated_loudness(x[i:i + w])
        if np.isfinite(v):
            best = max(best, v)
    return best


def envelope(y, ms=1):
    w = max(1, int(ms / 1000 * SR))
    n = len(y) // w
    return np.sqrt((y[: n * w].reshape(n, w) ** 2).mean(axis=1) + 1e-20)


def measure(y, cutoff=150):
    pk = np.abs(y).max()
    e = envelope(y, 1)
    epk = e.max()
    i_pk = int(np.argmax(e))
    above = np.nonzero(e > epk * 0.1)[0]
    i10 = above[0] if len(above) else 0
    i90 = int(np.argmax(e > epk * 0.5))  # (the attack: onset to -6 dB of the peak)
    first40 = int(np.argmax(np.abs(y) > pk * 0.01))
    seg = y[: int(0.05 * SR)]
    crest = 20 * np.log10(np.abs(seg).max() / (np.sqrt((seg ** 2).mean()) + 1e-12) + 1e-12)
    tail = y[-int(0.02 * SR):]
    tail_db = 20 * np.log10(np.sqrt((tail ** 2).mean()) / pk + 1e-12)
    last = e[-300:]
    blocks = [np.sqrt((b ** 2).mean()) for b in np.array_split(last, 6)] if len(last) >= 60 else [1, 0]
    falls = all(blocks[k + 1] <= blocks[k] * 1.25 for k in range(len(blocks) - 1))
    f, p = welch(y, SR, nperseg=min(4096, len(y)))
    pdb = 10 * np.log10(p + 1e-30)
    top = f[np.nonzero(pdb > pdb.max() - 60)[0][-1]]
    hi = p[f >= cutoff]
    purity = float(np.sort(hi)[-8:].sum() / (hi.sum() + 1e-30))
    sub = float(p[f < 100].sum() / p.sum())
    cen = float((f * p).sum() / p.sum())
    after = np.nonzero(e[i_pk:] < epk * db(-30))[0]
    decay = (after[0] if len(after) else len(e) - i_pk)
    return {"seconds": round(len(y) / SR, 3), "peak_db": round(20 * np.log10(pk), 2),
            "lufs_m_max": round(lufs_m_max(y), 2), "lead_ms": round(first40 / SR * 1000, 1),
            "rise_ms": float(max(0, i90 - i10)), "crest50_db": round(float(crest), 1),
            "first": round(float(abs(y[0])), 4), "last": round(float(abs(y[-1])), 4),
            "dc": round(float(y.mean()), 5), "tail_db": round(float(tail_db), 1), "tail_falls": bool(falls),
            "top_hz": int(top), "purity": round(purity, 3), "sub_share": round(sub, 3), "centroid_hz": int(cen),
            "decay30_ms": int(decay)}


def flags(m, kind, family, key, target):
    out = []
    lead_ok = LEAD_OK.get(key, 0.005 if kind != "air" else 0.06)
    if m["lead_ms"] > lead_ok * 1000:
        out.append(f"lead {m['lead_ms']} ms")
    if kind == "hit" and key not in LEAD_OK:
        if m["rise_ms"] > 8:
            out.append(f"rise {m['rise_ms']} ms")
        if m["crest50_db"] < 6:
            out.append(f"crest {m['crest50_db']} dB")  # (research: under ~6 dB = no transient)
    if kind in ("hit", "air") and family not in ("ui", "ui_big", "pickup") and m["purity"] >= 0.35:
        out.append(f"tonal {m['purity']}")
    if m["first"] >= 0.003 or m["last"] >= 0.003:
        out.append("edge click")
    if abs(m["dc"]) >= 0.002:
        out.append("dc")
    if m["tail_db"] > -45:
        out.append(f"tail {m['tail_db']} dB")
    if m["peak_db"] > -0.99:
        out.append("peak")
    if kind in ("hit", "air") and family not in ("step",) and m["top_hz"] < 12000:
        out.append(f"top {m['top_hz']} Hz")
    if family in ("boss", "merge") and key not in ("Lightning", "Siren") and m["sub_share"] < 0.1:
        out.append(f"sub {m['sub_share']}")
    lim = {"ui": 0.35, "ui_big": 0.4, "step": 0.3, "move": 0.6, "punch": 1.0}.get(family)
    if lim and m["seconds"] > lim:
        out.append(f"long {m['seconds']} s")
    return out


# ---------------------------------------------------------------- finishing
def limit(x, ceiling_db=-1.05):
    """A look-ahead peak limiter with no latency: the gain each sample needs, widened over 3 ms either side and
    smoothed over 4 ms (so it eases in before a peak and out after it), then a safety clip at the ceiling."""
    from scipy.ndimage import minimum_filter1d, uniform_filter1d
    c = db(ceiling_db)
    need = np.minimum(1.0, c / (np.abs(x) + 1e-12))
    g = uniform_filter1d(minimum_filter1d(need, int(0.006 * SR)), int(0.004 * SR))
    return np.clip(x * g, -c, c)


def finish(y, target, allow=2.0):
    """hp 30 Hz (no DC, no sub rumble under hearing), start on the first sound, end where it dies (-60 dB) with a
    fade, then level: momentary max to the family target, peaks held under -1 dBFS by a fast limiter."""
    y = hp(np.asarray(y, np.float64), 30)
    a = np.abs(y)
    st = int(np.argmax(a > a.max() * db(-45)))
    y = y[max(0, st - 2):]
    e = envelope(y, 5)
    alive = np.nonzero(e > e.max() * db(-60))[0]
    end = min(len(y), (alive[-1] + 1) * int(0.005 * SR) + int(0.01 * SR)) if len(alive) else len(y)
    y = y[:end]
    f = min(len(y) // 3, max(int(0.06 * SR), len(y) // 5))
    y[-f:] *= np.cos(np.linspace(0, np.pi / 2, f)) ** 2
    y[: 22] *= np.linspace(0, 1, 22)
    y = y / (np.abs(y).max() + 1e-12) * db(-6)
    meter = _meter()
    g = min(target - lufs_m_max(y, meter), -1.0 - 20 * np.log10(np.abs(y).max()) + allow)
    z = y
    for _ in range(6):
        z = y * db(g)
        if np.abs(z).max() > db(-1.2):
            z = limit(z)
        err = target - lufs_m_max(z, meter)
        if abs(err) < 0.2:
            break
        g = min(g + err, -1.0 - 20 * np.log10(np.abs(y).max()) + allow)
    z[: 22] *= np.linspace(0, 1, 22)
    z[-22:] *= np.linspace(1, 0, 22)
    return z.astype(np.float32)


def bands(y):
    f, p = welch(y, SR, nperseg=min(4096, len(y)))
    edges = 50 * 2 ** (np.arange(0, 28) / 3)
    return np.array([10 * np.log10(p[(f >= lo) & (f < lo * 2 ** (1 / 3))].sum() + 1e-20) for lo in edges if lo < 16000])


def band_diff(a, b):
    """Mean absolute difference (dB) of the two variants' 1/3-octave spectra, each set to the same overall level."""
    x, y = bands(a), bands(b)
    x, y = x - x.max(), y - y.max()
    keep = (x > -50) | (y > -50)
    return float(np.abs(x - y)[keep].mean())


def env_corr(a, b):
    ea, eb = envelope(a, 5), envelope(b, 5)
    n = max(len(ea), len(eb))
    ea, eb = np.pad(ea, (0, n - len(ea))), np.pad(eb, (0, n - len(eb)))
    return float(np.corrcoef(ea, eb)[0, 1])


def main(only):
    OUT.mkdir(parents=True, exist_ok=True)
    info_path = OUT / "info.json"
    info = json.loads(info_path.read_text()) if info_path.exists() and only else {}
    for idx, (key, slot, where, fn, nvar, family, kind, target, layers) in enumerate(K):
        if only and key not in only:
            continue
        USED.clear()
        rows, sigs = [], []
        allow = 2.0 if kind == "hit" else 5.0
        raws = []
        for v in range(nvar):
            rng = np.random.default_rng(1000 * idx + 17 * v + 5)
            raws.append(fn(rng, v))
        reach = [lufs_m_max(finish(r, target, allow)) for r in raws]
        eff = min(target, min(reach) + 0.3)
        for v in range(nvar):
            y = finish(raws[v], eff, allow)
            name = f"{key}_{v + 1}"
            write_audio(y[None], OUT / f"{name}.ogg")
            m = measure(y, 300 if family in ("punch", "big", "boss", "tester", "merge") else 150)
            m["flags"] = flags(m, kind, family, key, target)
            rows.append({"file": f"{name}.ogg", **m})
            sigs.append(y)
        pairs = [(i, j) for i in range(nvar) for j in range(i + 1, nvar)]
        corr = max((env_corr(sigs[i], sigs[j]) for i, j in pairs), default=0)
        bdiff = min((band_diff(sigs[i], sigs[j]) for i, j in pairs), default=99)
        distinct = all(env_corr(sigs[i], sigs[j]) < 0.97 or band_diff(sigs[i], sigs[j]) >= 1.0 for i, j in pairs)
        info[key] = {"lufs_m_level": round(eff, 1), "slot": slot or "NEW", "new_slot": slot is None, "plays_on": where, "family": family, "kind": kind,
                     "lufs_m_target": target, "layers": layers, "variants": rows,
                     "variant_env_corr_max": round(corr, 3), "variant_band_diff_min_db": round(bdiff, 2),
                     "variants_distinct": distinct,
                     "hit_at_s": LEAD_OK.get(key, 0.0),
                     "sources": sorted(USED) or ["own synthesis"],
                     "licence": ("VCSL samples: CC0 1.0 (Versilian Studios, github.com/sgossner/VCSL); "
                                 "synthesis + arrangement: original (mouthmixer tools/byf_sfx.py)")}
        lv = [r["lufs_m_max"] for r in rows]
        info[key]["variant_lufs_spread"] = round(max(lv) - min(lv), 2)
        bad = [f"{r['file']}: {', '.join(r['flags'])}" for r in rows if r["flags"]]
        if max(lv) - min(lv) > 2.0:
            bad.append(f"variant loudness spread {max(lv) - min(lv):.1f} LU")
        print(f"{key:16s} {nvar} var  LUFS-M {np.mean([r['lufs_m_max'] for r in rows]):6.1f}  "
              f"corr {corr:.2f} bd {bdiff:.1f}  {'OK' if not bad and distinct else 'FLAGS: ' + ('' if distinct else 'SAME ') + ' | '.join(bad)}", flush=True)
    order = [k[0] for k in K]
    info = {k: info[k] for k in order if k in info}
    info_path.write_text(json.dumps(info, indent=1, default=float))
    sheet(info)


# ---------------------------------------------------------------- the listening sheet (one page, about 4 minutes)
SHEET = [
    ("1. The punch combo (heard every few seconds)", [("PunchSwing", 1), ("PunchJab", 1), ("PunchSwing", 2), ("PunchCross", 1),
     ("PunchSwing", 3), ("PunchHook", 1), ("PunchSwing", 4), ("PunchFinisher", 1)], "Does a fist on a rusty steel mech sound like that? Too big / too small?"),
    ("2. Same sound, five takes (should feel like one sound, never a copy)", [("PunchJab", i) for i in range(1, 6)] +
     [("Footstep", i) for i in range(1, 6)] + [("UiTick", i) for i in range(1, 6)], "Any take that sticks out?"),
    ("3. Moving", [("Jump", 1), ("DoubleJump", 1), ("Dash", 1), ("Land", 1)], "Cartoon-real sneakers on a steel deck?"),
    ("4. Hits, KO, revive", [("PoundHit", 1), ("SlamThud", 1), ("Hurt", 1), ("Knockdown", 1), ("Out", 1), ("ReviveUp", 1)],
     "Funny and physical, never scary?"),
    ("5. Scrapjaw", [("Telegraph", 1), ("Stomp", 1), ("Stomp", 2), ("Quake", 1), ("Crackle", 1), ("Lightning", 1), ("Roar", 1),
     ("Siren", 1)], "A big rusty machine (not a monster, not a sci-fi beep)?"),
    ("6. MERGE! and the six merge moves", [("Merge", 1), ("MergeRockNado", 1), ("MergeBananaNado", 1), ("MergeBananaFall", 1),
     ("MergeFrostFall", 1), ("MergeTidalFall", 1), ("MergeBombNado", 1)], "Does each one sound like its name?"),
    ("7. Menus, cards, pickups", [("UiOpen", 1), ("UiBack", 1), ("Pop", 1), ("StickerPop", 1), ("OrbPick", 1), ("RunnerDing", 1),
     ("UiBuy", 1)], "Wood-and-card carnival UI, not a phone beep?"),
    ("8. The strength tester", [("TesterHit", 1), ("TesterRise", 1), ("TesterBell", 1), ("TesterHit", 2), ("TesterRise", 2),
     ("TesterFail", 1)], "Fairground high-striker?"),
]
MUSIC = [("Scrapyard Lounge v1 (ships today)", "../boss-your-friends/musicLobby.ogg"),
         ("Scrapyard Lounge v5 (carnival colour: accordion, glockenspiel, xylophone)", "../boss-your-friends/musicLobby_v5.ogg")]


def sheet(info):
    import html as H
    rows = []
    for title, items, q in SHEET:
        files = [f"{k}_{n}.ogg" for k, n in items if k in info]
        secs = sum(next(r["seconds"] for r in info[k]["variants"] if r["file"] == f"{k}_{n}.ogg") for k, n in items if k in info)
        names = ", ".join(f"{k} {n}" for k, n in items)
        rows.append(f"""<section><h2>{H.escape(title)}</h2><p class=m>{H.escape(names)} &middot; {secs:.0f} s</p>
<button onclick="playSeq({H.escape(json.dumps(files))}, this)">&#9654; play</button> <span class=q>{H.escape(q)}</span>
<label><input type=radio name="{H.escape(title)}" value=good> good</label>
<label><input type=radio name="{H.escape(title)}" value=redo> redo</label>
<input class=note placeholder="which one / what's wrong" data-t="{H.escape(title)}"></section>""")
    music = "".join(f"<p>{H.escape(t)}<br><audio controls preload=none src='{f}'></audio></p>" for t, f in MUSIC)
    page = f"""<!doctype html><meta charset=utf-8><title>BYF sound effects v1: listening sheet</title>
<style>body{{font:15px system-ui;max-width:760px;margin:24px auto;padding:0 12px}}section{{border-top:1px solid #ccc;padding:8px 0}}
h2{{font-size:16px;margin:4px 0}}.m{{color:#666;font-size:12px;margin:2px 0}}.q{{margin:0 8px}}.note{{width:100%;margin-top:4px}}
button{{font-size:15px}}</style>
<h1>Boss Your Friends: new sound effects (about 4 minutes)</h1>
<p>Headphones, game volume. Press play on each block in order. Each sound plays once, with a short gap. Mark good or redo
and say which one if something is off. Then press <b>copy my notes</b> and paste them to Claude.</p>
{''.join(rows)}
<section><h2>9. Lobby music (the only music question)</h2><p class=q>Keep v1, or do you like the carnival colour better?
Play the first 20 s of each.</p>{music}
<label><input type=radio name=music value=v1> keep v1</label> <label><input type=radio name=music value=v5> use v5</label></section>
<p><button onclick=copyNotes()>copy my notes</button> <span id=done></span></p>
<p class=m>All 147 files, their numbers and licences: info.json and notes.md in this folder.</p>
<script>
let busy=false;
async function playSeq(files, btn){{ if(busy) return; busy=true; btn.disabled=true;
 for(const f of files){{ const a=new Audio(f); await new Promise(r=>{{a.onended=r;a.onerror=r;a.play().catch(r);}});
  await new Promise(r=>setTimeout(r,450)); }} busy=false; btn.disabled=false; }}
function copyNotes(){{ const out=[]; document.querySelectorAll('section').forEach(s=>{{ const h=s.querySelector('h2').textContent;
 const c=s.querySelector('input[type=radio]:checked'); const n=s.querySelector('.note');
 out.push(h+': '+(c?c.value:'-')+(n&&n.value?' ('+n.value+')':'')); }});
 navigator.clipboard.writeText(out.join('\\n')).then(()=>document.getElementById('done').textContent='copied'); }}
</script>"""
    (OUT / "index.html").write_text(page, encoding="utf-8")


if __name__ == "__main__":
    main(set(sys.argv[1:]))
