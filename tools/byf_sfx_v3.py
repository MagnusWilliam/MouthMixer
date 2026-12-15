"""Boss Your Friends sound effects v3: the redo after the user's listen of v2 (2026-12-14, relayed by HQ v96), as
OPTIONS: 3-4 clearly different takes (A-D) per redone key, so the user picks ("give me like a bunch of options").

A = the first v3 recipe (fixed: punches high-passed and their low end stopped from ringing, no drum or cymbal layer
anywhere, the moving whoosh high-passed); B-D = other takes, recorded stock wherever it beats synthesis: Pixabay
(standing OK, user 2026-11-03; Pixabay Content License) in instruments/Pixabay-BYF (SOURCES.tsv: id, author, page, cdn).
Every option file is checked by tools/byf_sfx_spec.py (tonal lines, low ring, flutter, direction); the page by
tools/byf_sfx_v3_verify.py.

Output: listening/boss-your-friends-sfx-v3/ (git-ignored):
  options/<Key>_<A-D>_<n>.ogg + options.json   every option, levelled, with its numbers and sources
  <Key>_<n>.ogg + info.json                    the normal contract: kept keys = v2 files; redone keys = the picked option
  index.html (pick page) + notes.md (sources + licences)
Usage: python tools/byf_sfx_v3.py [key ...]          render (all: also copies kept keys, picks A by default)
       python tools/byf_sfx_v3.py --pick Punches=B Jump=C Siren=D ...   export the user's picks (Punches = all four)
       python tools/byf_sfx_v3.py --page               rebuild index.html + notes.md
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import byf_sfx as B  # noqa: E402
import byf_sfx_v2 as W  # noqa: E402

SR = B.SR
PX = B.V.parent / "Pixabay-BYF"
_meta = {}
for line in (PX / "SOURCES.tsv").read_text(encoding="utf-8").splitlines():
    if line.strip():
        i, au, page, _url = line.split("\t")
        _meta[i] = (au, page)


def P(name):
    """A Pixabay recording (mono, 44.1 kHz, start-trimmed, peak 1)."""
    au, page = _meta[name]
    B.USED.add(f"Pixabay-BYF/{name}.mp3 (Pixabay, {au}, pixabay.com/sound-effects/{page}/)")
    return B.load(str(PX / f"{name}.mp3")).copy()


def at_peak(x, pre=0.004):
    """Start the take just before its loudest moment (a punch's impact, not the whoosh before it)."""
    i = int(np.argmax(B.envelope(x, 1)))
    return x[max(0, int((i / 1000 - pre) * SR)):]


_slc = {}


class _Wrap(list):
    """A list that wraps its index (a take may hold fewer events than asked for)."""
    def __getitem__(self, i):
        return list.__getitem__(self, i % len(self))


def slices(name, n, length, gap=0.25):
    """The n loudest separate events of a long foley take (each starts 5 ms before its onset). Indexes wrap."""
    key = (name, n, round(length, 3), gap)
    B.USED.add(f"Pixabay-BYF/{name}.mp3 (Pixabay, {_meta[name][0]}, pixabay.com/sound-effects/{_meta[name][1]}/)")
    if key not in _slc:
        x = P(name)
        e = B.envelope(x, 5)
        order = np.argsort(e)[::-1]
        picks = []
        for i in order:
            if e[i] < e.max() * 0.08 or len(picks) >= n:
                break
            if all(abs(i - j) * 0.005 > gap for j in picks):
                picks.append(i)
        out = []
        picks = sorted(picks)
        starts = []
        for i in picks:
            j = i
            while j > 0 and e[j - 1] > e[i] * 0.1 and (i - j) * 0.005 < 0.12:
                j -= 1
            starts.append(max(0, int((j * 0.005 - 0.005) * SR)))
        for a, st in enumerate(starts):
            nxt = starts[a + 1] - int(0.01 * SR) if a + 1 < len(starts) else len(x)
            seg = x[st: min(st + int(length * SR), nxt)]
            out.append(B.cut(seg, len(seg) / SR, 0.3))
        _slc[key] = _Wrap(out)
    return _slc[key]


def window(x, sec, lead=0.4, frac=0.8):
    """`sec` seconds starting `lead` s before the take first reaches `frac` of its loudness (a siren at full cry)."""
    e = B.envelope(x, 20)
    i = int(np.argmax(e > e.max() * frac)) * int(0.02 * SR)
    st = max(0, i - int(lead * SR))
    y = x[st: st + int(sec * SR)]
    return np.pad(y, (0, int(sec * SR) - len(y)))


# ---------------------------------------------------------------- 1-2. punches: blunt glove on body, no drum
CORES = ["punch_classic", "punch_u05", "punch_u06", "punch_power", "punch_impact"]


def punch3(rng, v, size):
    """A recorded punch (aligned to its impact, re-pitched by size) + a real body hit from a slaps-and-body-hits foley
    take (the meat) + a soft cloth thump. Hook and finisher add the same punch an octave-ish down for weight; the
    finisher a deep punch and room. No drum skins, no ringing plate."""
    L = [0.32, 0.4, 0.55, 0.9][size]
    r = [1.06, 1.0, 0.93, 0.85][size] * rng.uniform(0.97, 1.03)
    core = B.hp(B.pitch(at_peak(P(CORES[(v + size) % len(CORES)])), r), 80)
    meat = B.lp(B.pitch(slices("punch_slaps", 12, 0.25)[(3 * v + size) % 12], 0.85 * r), 5000)
    n = int(0.15 * SR)
    tt = np.arange(n) / SR
    cloth = B.lp(rng.standard_normal(n), 350, 4) * np.exp(-tt / 0.035) * np.minimum(1, tt / 0.002)
    layers = [(core, 0, 0), (meat, 0, -7 + size), (cloth, 0, -11)]
    if size >= 2:
        layers.append((B.lp(B.pitch(core, 0.7), 450), 0, -8))
    if size == 3:
        layers.append((B.hp(B.pitch(at_peak(P("punch_u04")), 0.9), 75), 0, -4))
    y = B.mix(L, *layers)
    return B.verb(y, 0.25, 0.03 + 0.03 * size) if size >= 1 else y


def r_jab(rng, v):
    return punch3(rng, v, 0)


def r_cross(rng, v):
    return punch3(rng, v, 1)


def r_hook(rng, v):
    return punch3(rng, v, 2)


def r_finisher(rng, v):
    return punch3(rng, v, 3)


# ---------------------------------------------------------------- 3. moving: foot, cloth, air (recorded)
def r_jump(rng, v):
    """A recorded jacket swish + a recorded whoosh, pitched up a little, + a quiet sneaker push."""
    cloth = B.pitch(slices("mv_jacketwoosh", 6, 0.4)[v % 6], rng.uniform(1.05, 1.15))
    whoosh = B.hp(B.cut(B.pitch(P("mv_simplewhoosh"), rng.uniform(1.25, 1.45)), 0.35, 0.4), 300, 4)
    push = B.lp(slices("mv_sneakertiles", 10, 0.12)[v % 10], 3000)
    return B.mix(0.42, (cloth, 0, 0), (whoosh, 0.0, -3), (push, 0, -13))


def r_doublejump(rng, v):
    """The air jump: a shirt flap and a light whoosh, then a second jacket swish (the flip)."""
    flap = B.pitch(slices("mv_shirt", 8, 0.3)[v % 8], rng.uniform(1.1, 1.25))
    whoosh = B.cut(B.pitch(at_peak(P("mv_lightwhoosh"), 0.15), rng.uniform(1.1, 1.3)), 0.4, 0.4)
    flip = B.pitch(slices("mv_jacketwoosh", 6, 0.4)[(v + 3) % 6], 1.2)
    return B.mix(0.5, (flap, 0, -2), (whoosh, 0, 0), (flip, rng.uniform(0.09, 0.12), -5))


def r_dash(rng, v):
    """A burst forward: a recorded whoosh (a touch lower) with a jacket swish riding it."""
    whoosh = B.hp(B.cut(B.pitch(P("mv_simplewhoosh"), rng.uniform(0.85, 1.0)), 0.55, 0.35), 220, 4)
    cloth = slices("mv_jacketwoosh", 6, 0.45)[(v + 1) % 6]
    return B.mix(0.55, (whoosh, 0, 0), (cloth, 0.01, -3))


def r_dash_nojacket(rng, v):
    """Dash A without the jacket swish (the user's v3 pick: 'remove the jacket swish if you can'): the recorded whoosh
    alone, same take and pitch as A."""
    return B.hp(B.cut(B.pitch(P("mv_simplewhoosh"), rng.uniform(0.85, 1.0)), 0.55, 0.35), 220, 4)


def r_land(rng, v):
    """Feet on the deck: a recorded landing (body + shoes), a sneaker scuff, cloth settling."""
    core = [P("mv_land2"), P("mv_humanimpact"), slices("mv_landtile", 6, 0.45)[0], slices("mv_landtile", 6, 0.45)[2]][v % 4]
    core = B.cut(at_peak(core, 0.01), 0.45, 0.4)
    scuff = B.lp(slices("mv_sneakertiles", 10, 0.12)[(v + 4) % 10], 3500)
    settle = B.pitch(slices("mv_shirt", 8, 0.3)[(v + 2) % 8], 0.9)
    return B.mix(0.5, (core, 0, 0), (scuff, 0.01, -10), (settle, 0.03, -13))


# ---------------------------------------------------------------- 5. Scrapjaw: recorded electricity + siren
def r_crackle(rng, v):
    """The laser charge: a recorded energy charge-up (the 1.1 s up to its peak, a little lower and heavier), real
    high-voltage arcing growing under it, a sub swell; it peaks and lets go."""
    x = P(["charge_y2", "charge_y4", "charge_full"][v % 3])
    x = B.pitch(x, [0.88, 0.85, 0.8][v % 3])
    e = B.envelope(x, 50)
    pk = (int(np.argmax(e)) + 1) * int(0.05 * SR)
    seg = x[max(0, pk - int(1.1 * SR)): pk + int(0.15 * SR)]
    seg = np.pad(seg, (int(1.25 * SR) - len(seg), 0))
    tt = B.t(1.25)
    g = np.where(tt < 1.1, (tt / 1.1) ** 1.5, np.exp(-(tt - 1.1) / 0.05))
    arc = B.cut(slices("zap_arcing", 6, 1.3, 1.0)[v % 6], 1.25, 0.05)[: len(tt)]
    arc = np.pad(arc, (0, len(tt) - len(arc))) * g
    sub = B.lp(rng.standard_normal(len(tt)), 90, 4) * g
    return B.mix(1.25, (seg, 0, 0), (arc, 0, -9), (sub, 0, -10))


def r_laser(rng, v):
    """The eye laser / lightning: a recorded electric discharge or zap (pitched a touch down so it is heavy, not a
    toy), real arcing crackle under it, a low thump. Recorded electricity, nothing synthesized but the thump."""
    core = [P("zap_discharge"), P("zap_zap"), P("zap_elzap001"), slices("zap_arcing", 6, 0.9, 1.0)[1]][v % 4]
    core = B.pitch(at_peak(core, 0.01), [0.9, 0.85, 0.9, 0.95][v % 4])
    arc = B.cut(slices("zap_arcing", 6, 0.9, 1.0)[(v + 2) % 6], 0.9, 0.5)
    thump = B.lp(at_peak(P("h3_hardheavy")), 250)
    return B.verb(B.mix(1.0, (core, 0, 0), (arc, 0.02, -10), (thump, 0, -9)), 0.35, 0.08)


def r_siren(rng, v):
    """The disaster alarm: a recorded air-raid / civil-defence siren at full cry (2.6 s window), cleaned up
    (no rumble under 120 Hz), a little open-air space. Clear, recognisable, nothing layered over it."""
    x = P(["siren_civil", "siren_lazy", "siren_alarm", "siren_scary"][v % 4])
    y = B.hp(window(x, 2.6, 0.35), 120)
    return B.verb(y, 0.5, 0.1)


# ---------------------------------------------------------------- 7. OrbPick: soft, satisfying energy
def r_orb(rng, v):
    """A soft 'fwum' of energy: a breathy resonant hum (noise through narrow bands at the note and its octave) and a
    soft chorused tone gliding up a fourth as it blooms in (30 ms), then easing away; a gentle air breath and a faint
    fizz. Round and quiet-edged: no buzz, no zip, no click."""
    f0 = [330, 370, 294, 349][v % 4]
    sec = 0.48
    tt = B.t(sec)
    f = f0 * (1 + 0.335 * (1 - np.exp(-tt / 0.05)))
    env = np.sin(np.pi / 2 * np.minimum(1, tt / 0.03)) * np.exp(-np.maximum(0, tt - 0.03) / 0.12)
    tone = np.zeros(len(tt))
    for d in (1.0, 1.0023, 0.9977):
        ph = 2 * np.pi * np.cumsum(f * d) / SR
        tone += np.sin(ph) + 0.3 * np.sin(2 * ph + 0.5) + 0.08 * np.sin(3 * ph + 1.0)
    noise = rng.standard_normal(len(tt))
    breathy = B.bp(noise, f0 * 1.25, f0 * 1.4, 4) + 0.5 * B.bp(noise, f0 * 2.5, f0 * 2.8, 4)
    breath = W.air(0.35, 500, 2500, rng, 0.25, 0.7, 0.6, 6000)
    fizz = B.crackle(0.3, rng, 40, -0.8, 3000, 9000) * np.exp(-B.t(0.3) / 0.08)
    y = B.mix(sec, (B.lp(tone * env, 2500), 0, 0), (breathy * env, 0, -4), (breath, 0, -12), (fizz, 0.04, -24))
    return B.verb(y, 0.35, 0.12)


# ---------------------------------------------------------------- 8. strength tester
def r_testerhit(rng, v):
    """The mallet on the pad, carnival-big: a wooden mallet WHACK (slapstick + low wood + drum), a recorded power punch
    for the oomph, a cymbal crash and a ratchet spin-off: flamboyant, a show."""
    return B.verb(B.mix(1.1, (B.S("slap", rng, k=v), 0, 0), (B.pitch(B.S("bd", rng, k=v + 4), 0.9), 0.002, -2),
                        (B.lp(B.pitch(B.S("wood", rng, k=v), 0.55), 3000), 0, -8),
                        (B.pitch(at_peak(P("punch_power")), 0.9), 0, -5),
                        (B.cut(B.S("crash", rng, k=v), 1.0, 0.6), 0.008, -5),
                        (B.cut(B.pitch(B.S("ratchet_fast", rng, k=v), 1.4), 0.25, 0.4), 0.04, -12)), 0.45, 0.12)


def r_testerrise(rng, v):
    """The puck climbing: the ratchet clicking faster and higher all the way up, a rising air swish under it."""
    lo, hi = [(0.7, 2.0), (0.75, 2.1), (0.65, 1.9)][v % 3]
    rat = B.cut(B.glide(B.S("ratchet_fast", rng, k=v), lo, hi), 0.8, 0.15)
    rise = W.air(0.8, 250, 3500, rng, 0.95, 0.0, 0.6, 9000, env=lambda u: 0.3 + 0.7 * u)
    return B.mix(0.85, (rat, 0, -3), (rise, 0, 0))


def r_testerbell(rng, v):
    """The win: the puck clacks into a recorded bell - one clean, bright, ringing DING - with a soft shimmer."""
    ding = B.pitch(at_peak(P("bell_ding"), 0.002), [1.0, 0.94, 1.06][v % 3])
    clack = B.dec(B.pitch(B.S("anvil", rng, k=v), 1.6), 0.04)
    return B.verb(B.mix(2.4, (ding, 0, 0), (clack, 0, -12), (B.cut(B.S("crash", rng, k=v), 1.5, 0.6), 0.01, -22)), 0.4, 0.1)


def r_testerfail(rng, v):
    """The puck drops back: a sad trombone, four notes stepping DOWN a semitone each ('wah wah wah waaah'), the last a
    long fall through a plunger."""
    root = ["D2", "E2"][v % 2]
    src = W.SV(W.TBN + "Fall", f"Trombone_Fall_{root}_*.wav", k=0)
    notes = []
    for i in range(3):
        n = B.cut(B.pitch(src[: int(0.5 * SR)], 2 ** (-i / 12)), 0.3, 0.35)
        tn = B.t(len(n) / SR)
        notes.append((W.wah(n, np.minimum(1, tn / 0.07) * (1 - 0.4 * np.clip((tn - 0.12) / 0.15, 0, 1))), 0.05 + 0.32 * i, 0))
    last = B.glide(W.SV(W.TBN + "Fall", f"Trombone_Fall_{root}_*.wav", k=0), 2 ** (-3 / 12), 2 ** (-8 / 12))
    tl = B.t(len(last) / SR)
    last = W.wah(last, np.minimum(1, tl / 0.1) * np.clip(1 - (tl - 0.3) / (tl[-1] - 0.3 + 1e-9), 0, 1) ** 0.7)
    L = 0.05 + 0.96 + len(last) / SR + 0.15
    return B.verb(B.mix(L, (B.lp(B.pitch(B.S("wood", rng, k=v), 0.6), 3000), 0, -8), *notes, (last, 1.01, 0)), 0.45, 0.12)


# ================================================================ v3 OPTIONS (the user: "give me like a bunch of options,
# so then I'll just pick the best one"). A = the v3 recipe above (fixed after its first run); B-D are clearly
# different takes, stock recordings wherever they beat synthesis. No drum, toy, whistle, horn, cymbal, scratch,
# clap or 8-bit sound in any option (byf_sfx_spec.py checks every file).
def build(x, src_sec, ratio, after=0.08):
    """A riser's build: `src_sec` seconds up to its loudest moment, varisped by `ratio` (shorter and higher, so it
    still climbs), a quick let-go after the peak."""
    e = B.envelope(x, 20)
    e = np.convolve(e, np.ones(5) / 5, mode="same")
    pk = int(np.argmax(e)) * int(0.02 * SR)
    seg = x[max(0, pk - int(src_sec * SR)): pk + int(after * SR)].copy()
    seg[: int(0.03 * SR)] *= np.linspace(0, 1, int(0.03 * SR))
    return B.cut(B.pitch(seg, ratio), len(seg) / SR / ratio, 0.1)


def hum(rng, v, sec=0.48):
    """The soft energy hum of OrbPick A (for layering)."""
    return r_orb(rng, v)


# ---------------------------------------------------------------- punches: one letter for all four sizes
def punch_b(rng, v, size):
    """B: Universfield recorded punches only, lightly processed (aligned, re-pitched by size, hp 80 Hz)."""
    cores = ["punch_classic", "punch_u05", "punch_u06", "punch_power", "punch_impact", "p3_punch03", "p3_punch05"]
    r = [1.05, 1.0, 0.94, 0.88][size] * rng.uniform(0.97, 1.03)
    y = B.hp(B.pitch(at_peak(P(cores[(2 * v + size) % len(cores)])), r), 80)
    y = B.cut(y, [0.35, 0.45, 0.6, 0.9][size], 0.4)
    return B.verb(y, 0.25, 0.02 + 0.03 * size) if size else y


def punch_c(rng, v, size):
    """C: real body hits from two slaps-and-body-hits foley takes (no designed punch) + a low cloth thump."""
    pool = slices("punch_slaps", 12, 0.3) + slices("p3_hitface", 3, 0.3)
    r = [1.0, 0.92, 0.84, 0.75][size] * rng.uniform(0.97, 1.03)
    a = B.cut(B.lp(B.pitch(pool[(4 * v + 3 * size) % len(pool)], r), 6000), 0.2, 0.5)
    b = B.cut(B.lp(B.pitch(pool[(4 * v + 3 * size + 7) % len(pool)], r * 0.8), 2500), 0.2, 0.5)
    n = int(0.18 * SR)
    tt = np.arange(n) / SR
    cloth = B.lp(rng.standard_normal(n), 260, 4) * np.exp(-tt / (0.03 + 0.01 * size)) * np.minimum(1, tt / 0.002)
    y = B.mix([0.35, 0.45, 0.6, 0.9][size], (a, 0, 0), (b, 0.004, -6 + size), (cloth, 0, -15 + size))
    return B.verb(y, 0.25, 0.03 + 0.03 * size) if size else y


def punch_d(rng, v, size):
    """D: other recorded punches (soraatwod 'Punch', DRAGON-STUDIO punches), hp 90 Hz, + a body-hit slice."""
    cores = ["p3_sorapunch", "p3_dragonpunch", "p3_hardpunch", "p3_sorapunch", "p3_dragonpunch"]
    r = [1.04, 1.0, 0.94, 0.88][size] * rng.uniform(0.97, 1.03)
    core = tight(B.hp(B.pitch(at_peak(P(cores[(v + size) % len(cores)])), r), 90), 320, 0.03 + 0.01 * size)
    meat = B.lp(B.pitch(slices("punch_slaps", 12, 0.25)[(5 * v + size) % 12], 0.85 * r), 5000)
    y = B.mix([0.35, 0.45, 0.6, 0.9][size], (core, 0, 0), (meat, 0, -9 + size))
    return B.verb(y, 0.25, 0.03 + 0.03 * size) if size else y


def tight(x, f=180, tau=0.035):
    """Keep a punch's low thud but stop it ringing (a ringing low end is what reads as a drum): the part under `f`
    dies with `tau` after the hit; everything above is untouched."""
    lo = B.lp(x, f, 4)
    i = int(np.argmax(np.abs(lo)))
    g = np.ones(len(x))
    g[i:] = np.exp(-np.arange(len(x) - i) / SR / tau)
    return B.hp((x - lo) + lo * g, 60, 2)


def _sz(f, size):
    return lambda rng, v: tight(f(rng, v, size), tau=0.03 + 0.012 * size)


def _t(f, size):
    return lambda rng, v: tight(f(rng, v), tau=0.03 + 0.012 * size)


# ---------------------------------------------------------------- moving
def whoosh_only(rng, v, kind):
    """B: one recorded whoosh, no cloth, no feet (hp 250 Hz: no hum)."""
    pool = {"jump": ["m3_whooshfx2", "mv_lightwhoosh", "m3_whooshfx1"],
            "dj": ["mv_lightwhoosh", "m3_whooshfx2", "m3_whooshfx1"],
            "dash": ["m3_whooshfx1", "mv_simplewhoosh", "m3_whooshfx2"]}[kind]
    r = {"jump": 1.3, "dj": 1.15, "dash": 0.95}[kind] * [1.0, 1.12, 0.9, 1.22, 0.95][v % 5]
    L = {"jump": 0.4, "dj": 0.5, "dash": 0.55}[kind]
    return B.cut(B.hp(at_peak(B.pitch(P(pool[v % 3]), r), 0.12), 250, 4), L, 0.4)


def cloth_only(rng, v, kind):
    """C: cloth foley only (jacket, shirt, sword-swish-with-cloth), no whoosh, no feet."""
    if kind == "jump":
        return B.cut(B.pitch(slices("mv_jacketwoosh", 6, 0.4)[(v + 2) % 6], rng.uniform(1.15, 1.3)), 0.4, 0.4)
    if kind == "dj":
        a = B.pitch(slices("mv_shirt", 8, 0.3)[(v + 3) % 8], 1.25)
        b = B.pitch(slices("mv_clothmoves", 6, 0.35)[v % 6], 1.15)
        return B.mix(0.5, (a, 0, 0), (b, 0.1, -3))
    return B.cut(B.pitch(slices("mv_swordcloth", 6, 0.5)[v % 6], rng.uniform(0.9, 1.0)), 0.55, 0.35)


def game_foley(rng, v, kind):
    """D: a real shoe push / toe tap from a running-shoes jumps take, with a short recorded whoosh."""
    shoe = B.lp(slices("m3_toetapjumps", 8, 0.18)[(2 * v + (kind == "dj")) % 8], 5000)
    wh = B.hp(B.pitch(at_peak(P(["m3_whooshfx2", "m3_whooshfx1"][v % 2]), 0.1),
                      {"jump": 1.35, "dj": 1.2, "dash": 1.0}[kind] * [1.0, 1.1, 0.9, 1.18, 0.95][v % 5]), 250, 4)
    L = {"jump": 0.42, "dj": 0.5, "dash": 0.55}[kind]
    return B.mix(L, (shoe, 0, -2 if kind != "dash" else -6), (B.cut(wh, L, 0.4), 0.01, 0))


def land_b(rng, v):
    """B: the recorded landing alone (body + shoes), no cloth layer."""
    core = [P("mv_land2"), P("mv_humanimpact"), slices("mv_landtile", 6, 0.45)[1], slices("mv_landtile", 6, 0.45)[3]][v % 4]
    return B.cut(B.hp(at_peak(core, 0.01), 70), 0.45, 0.4)


def land_c(rng, v):
    """C: cloth foley settling over a soft low body thump (no shoe)."""
    a = B.pitch(slices("mv_clothmoves", 6, 0.4)[(v + 2) % 6], 0.9)
    b = B.lp(at_peak(slices("mv_landtile", 6, 0.45)[(v + 4) % 6], 0.01), 700)
    return B.mix(0.45, (b, 0, 0), (a, 0.005, -4))


def land_d(rng, v):
    """D: a real shoe landing from the running-shoes jumps take over a soft recorded body thump."""
    x = B.cut(at_peak(slices("m3_toetapjumps", 8, 0.35)[(2 * v + 1) % 8], 0.006), 0.15, 0.5)
    body = B.lp(at_peak(P(["mv_humanimpact", "mv_land2"][v % 2]), 0.01), 400)
    return B.verb(B.mix(0.4, (B.hp(x, 60), 0, 0), (B.cut(B.hp(body, 70), 0.35, 0.5), 0, -11)), 0.2, 0.04)


# ---------------------------------------------------------------- Scrapjaw
def crackle_take(rng, v, names, r):
    x = B.pitch(P(names[v % len(names)]), r)
    e = B.envelope(x, 50)
    pk = (int(np.argmax(e)) + 1) * int(0.05 * SR)
    seg = x[max(0, pk - int(1.1 * SR)): pk + int(0.15 * SR)]
    seg = np.pad(seg, (int(1.25 * SR) - len(seg), 0))
    tt = B.t(1.25)
    g = np.where(tt < 1.1, (tt / 1.1) ** 1.2, np.exp(-(tt - 1.1) / 0.05))
    return seg * g


def crackle_b(rng, v):
    """B: no whine at all: a recorded wind-tunnel build (air rushing in) with real arcing growing over it."""
    air_ = build(P("r3_windtunnel"), 2.0, [1.6, 1.5, 1.4][v % 3], 0.05)
    n = len(air_)
    tt = np.arange(n) / SR
    g = (tt / tt[-1]) ** 1.5
    arc = B.cut(slices("zap_arcing", 6, 1.4, 1.0)[(v + 1) % 6], n / SR, 0.05)
    arc = np.pad(arc, (0, n - len(arc))) * g
    return B.mix(n / SR + 0.1, (air_, 0, 0), (arc, 0, -2))


def crackle_c(rng, v):
    """C: a recorded laser charge-zap riding real high-voltage arcing that grows to the peak."""
    a = crackle_take(rng, v, ["laser_chargezap"], [0.95, 0.88, 0.82][v % 3])
    tt = B.t(1.25)
    g = np.where(tt < 1.1, (tt / 1.1) ** 1.5, np.exp(-(tt - 1.1) / 0.05))
    arc = B.cut(slices("zap_arcing", 6, 1.3, 1.0)[(v + 3) % 6], 1.25, 0.05)[: len(tt)]
    arc = np.pad(arc, (0, len(tt) - len(arc))) * g
    return B.mix(1.25, (a, 0, 0), (arc, 0, -4))


def crackle_d(rng, v):
    """D: charge_full only, pitched well down (heavy, slow), nothing layered."""
    return crackle_take(rng, v, ["charge_full"], [0.7, 0.66, 0.62][v % 3])


def laser_take(core, arc_k, rng, r):
    core = B.pitch(at_peak(core, 0.01), r)
    arc = B.cut(slices("zap_arcing", 6, 0.9, 1.0)[arc_k % 6], 0.9, 0.5)
    thump = B.lp(at_peak(P("h3_hardheavy")), 250)
    return B.verb(B.mix(1.0, (core, 0, 0), (arc, 0.02, -12), (thump, 0, -10)), 0.35, 0.08)


def laser_b(rng, v):
    """B: recorded electric shocks and sparks (vvshock / spark / a light-arc crack)."""
    core = [P("zap_vvshock"), P("zap_spark"), slices("zap_light", 6, 0.9, 1.0)[v], P("zap_vvshock")][v % 4]
    return laser_take(core, v + 1, rng, [0.9, 0.9, 0.85, 0.8][v % 4])


def laser_c(rng, v):
    """C: recorded sci-fi laser shots (laser_zap / laser_heavy), heavier, with arcing under."""
    return laser_take(P(["laser_heavy", "laser_zap", "laser_heavy", "laser_zap"][v % 4]), v + 3, rng, [0.95, 0.85, 0.85, 0.75][v % 4])


def laser_d(rng, v):
    """D: raw high-voltage arcing only (the loudest cracks of a real 30 s take), a little room."""
    a = slices("zap_arcing", 6, 0.9, 1.0)[v % 6]
    return B.verb(B.cut(at_peak(a, 0.005), 0.9, 0.5), 0.35, 0.08)


def siren_take(name, v, r=1.0):
    x = B.pitch(P(name), r)
    y = B.hp(window(x, 2.6, 0.35 + 0.5 * (v % 2)), 120)
    return B.verb(y, 0.5, 0.1)


# ---------------------------------------------------------------- orb
def orb_b(rng, v):
    """B: a recorded magical whoosh, its swell squeezed to half a second (pitched up a little), soft top."""
    x = build(P("o3_magicwhoosh"), 0.9, [1.6, 1.7, 1.5, 1.8][v % 4], 0.25)
    return B.verb(B.lp(x, 6000), 0.3, 0.1)


def orb_c(rng, v):
    """C: a recorded airy sci-fi whoosh (no chirp), cut to its soft bloom, low-passed."""
    x = B.pitch(at_peak(P("o3_anime24"), 0.12), [1.2, 1.3, 1.1, 1.35][v % 4])
    return B.verb(B.cut(B.lp(x, 5000), 0.5, 0.6), 0.3, 0.1)


def orb_d(rng, v):
    """D: hybrid: the B whoosh with A's soft energy hum blooming inside it."""
    return B.mix(0.85, (orb_b(rng, v), 0, 0), (r_orb(rng, v), 0.03, -5))


# ---------------------------------------------------------------- strength tester
def testerhit_a(rng, v):
    """A (v3 minus its drum and cymbal): slapstick + low wood + a recorded power punch + a recorded heavy impact +
    the ratchet spinning off."""
    return B.verb(B.mix(1.0, (B.S("slap", rng, k=v), 0, 0), (B.lp(B.pitch(B.S("wood", rng, k=v), 0.55), 3000), 0, -6),
                        (B.pitch(at_peak(P("punch_power")), 0.9), 0, -4), (B.hp(at_peak(P("h3_hardheavy")), 50), 0, -4),
                        (B.cut(B.pitch(B.S("ratchet_fast", rng, k=v), 1.4), 0.25, 0.4), 0.04, -12)), 0.45, 0.12)


def testerhit_b(rng, v):
    """B: a recorded hammer smash with a recorded heavy impact under it."""
    return B.verb(B.mix(1.2, (B.cut(at_peak(P("h3_hammersmash"), 0.004), 1.2, 0.5), 0, 0),
                        (B.hp(at_peak(P("h3_hardheavy")), 50), 0, -3 - v)), 0.4, 0.1)


def testerhit_c(rng, v):
    """C: a recorded heavy crack on a wooden shield (the mallet on wood) + a recorded heavy impact."""
    return B.verb(B.mix(1.1, (at_peak(P("h3_woodshield"), 0.004), 0, 0),
                        (B.hp(B.pitch(at_peak(P("h3_hardheavy")), [1.0, 0.92, 1.06][v % 3]), 50), 0, -4)), 0.45, 0.12)


def testerhit_d(rng, v):
    """D: a real wooden mallet on metal (one strike of a workshop take) + a recorded heavy impact + the ratchet
    spinning off: the carnival machine."""
    m = slices("h3_malletmetal", 8, 0.6)[(2 * v + 1) % 8]
    return B.verb(B.mix(1.0, (m, 0, 0), (B.hp(at_peak(P("h3_hardheavy")), 50), 0, -3),
                        (B.cut(B.pitch(B.S("ratchet_fast", rng, k=v), 1.4), 0.3, 0.4), 0.05, -10)), 0.45, 0.12)


def rise_take(name, src, ratio, v):
    return build(P(name), src, ratio * [1.0, 1.05, 0.95][v % 3], 0.06)


def testerrise_b(rng, v):
    """B: a recorded wind-tunnel rise, its build squeezed into 0.9 s (still climbing)."""
    return rise_take("r3_windtunnel", 1.6, 1.8, v)


def testerrise_c(rng, v):
    """C: a recorded whoosh riser's build, squeezed into 0.9 s."""
    return rise_take("r3_whooshriser", 1.7, 1.9, v)


def testerrise_d(rng, v):
    """D: a big air rise: the wind-tunnel build and the whoosh riser together."""
    return B.mix(0.95, (testerrise_b(rng, v), 0, 0), (testerrise_c(rng, v), 0, -3))


def bell_take(name, v, r, clack=-14, tail=2.4):
    ding = B.pitch(at_peak(P(name), 0.002), r)
    rng = np.random.default_rng(v)
    clk = B.dec(B.pitch(B.S("anvil", rng, k=v), 1.6), 0.04)
    return B.verb(B.mix(tail, (B.cut(ding, tail, 0.4), 0, 0), (clk, 0, clack)), 0.4, 0.1)


def testerbell_a(rng, v):
    """A: the recorded bell DING (three tunings and strike strengths), a puck clack."""
    return bell_take("bell_ding", v, [1.0, 0.9, 1.12][v % 3], [-14, -8, -20][v % 3])


def testerbell_b(rng, v):
    """B: a recorded bright bell ring (short, high)."""
    return bell_take("bell_ring", v, [1.0, 0.89, 0.8][v % 3], -14, 1.6)


def testerbell_c(rng, v):
    """C: a recorded bell rung three times (ding-ding-ding: a winner's bell)."""
    return bell_take("bell_opening", v, [1.0, 0.94, 0.89][v % 3], -14, 1.6)


def testerbell_d(rng, v):
    """D: a recorded large bell, long ring-out (a big win)."""
    return bell_take("bell_fx", v, [1.0, 1.12, 0.94][v % 3], -12, 2.6)


def testerfail_b(rng, v):
    """B: one long trombone note sliding down 9 semitones through a plunger ('waaaah'), a soft wood knock first."""
    root = ["E2", "D2"][v % 2]
    x = B.glide(W.SV(W.TBN + "Fall", f"Trombone_Fall_{root}_*.wav", k=0), 1.0, 2 ** (-9 / 12))
    tl = B.t(len(x) / SR)
    x = W.wah(x, np.minimum(1, tl / 0.08) * np.clip(1 - (tl - 0.2) / (tl[-1] - 0.2 + 1e-9), 0, 1) ** 0.6)
    return B.verb(B.mix(len(x) / SR + 0.2, (B.lp(B.pitch(B.S("wood", rng, k=v), 0.6), 3000), 0, -10), (x, 0.06, 0)), 0.45, 0.12)


def testerfail_c(rng, v):
    """C: a recorded 'wah wah wah waaah' sad trombone (stock), trimmed."""
    return B.cut(B.pitch(P("f3_wahwah"), [1.0, 0.94][v % 2]), 3.6, 0.25)


def testerfail_d(rng, v):
    """D: a recorded comedic fail sting that slides down (stock)."""
    x = B.pitch(P("f3_comedicfail"), [1.0, 0.92][v % 2])
    e = B.envelope(x, 5)
    x = x[max(0, int(np.argmax(e > e.max() * 0.1)) * int(0.005 * SR) - int(0.005 * SR)):]
    return B.cut(x, 2.6, 0.3)


def _k(f, kind):
    return lambda rng, v: f(rng, v, kind)


OPTS = {  # key: {letter: (recipe, what is in it)}
    "PunchJab": {"A": (_t(r_jab, 0), "v3: recorded punch + body-hit foley + cloth thump"), "B": (_sz(punch_b, 0), "Universfield punches only"),
                 "C": (_sz(punch_c, 0), "real body-hit foley + low cloth thump"), "D": (_sz(punch_d, 0), "other recorded punches + body hit")},
    "PunchCross": {"A": (_t(r_cross, 1), ""), "B": (_sz(punch_b, 1), ""), "C": (_sz(punch_c, 1), ""), "D": (_sz(punch_d, 1), "")},
    "PunchHook": {"A": (_t(r_hook, 2), ""), "B": (_sz(punch_b, 2), ""), "C": (_sz(punch_c, 2), ""), "D": (_sz(punch_d, 2), "")},
    "PunchFinisher": {"A": (_t(r_finisher, 3), ""), "B": (_sz(punch_b, 3), ""), "C": (_sz(punch_c, 3), ""), "D": (_sz(punch_d, 3), "")},
    "Jump": {"A": (r_jump, "cloth swish + whoosh + sneaker push"), "B": (_k(whoosh_only, "jump"), "one recorded whoosh"),
             "C": (_k(cloth_only, "jump"), "jacket swish only"), "D": (_k(game_foley, "jump"), "real shoe push + short whoosh")},
    "DoubleJump": {"A": (r_doublejump, "shirt flap + light whoosh + a second swish"), "B": (_k(whoosh_only, "dj"), "one recorded whoosh"),
                   "C": (_k(cloth_only, "dj"), "two cloth flaps"), "D": (_k(game_foley, "dj"), "real shoe tap + whoosh")},
    "Dash": {"A": (r_dash, "whoosh + jacket swish"), "B": (_k(whoosh_only, "dash"), "one recorded whoosh"),
             "C": (_k(cloth_only, "dash"), "sword-swish cloth foley"), "D": (_k(game_foley, "dash"), "shoe push + whoosh"),
             "E": (r_dash_nojacket, "A without the jacket swish (user pick, 12-14)")},
    "Land": {"A": (r_land, "recorded landing + scuff + cloth"), "B": (land_b, "recorded landing only"),
             "C": (land_c, "soft body thump + cloth settle"), "D": (land_d, "real shoe landing + soft body thump")},
    "Crackle": {"A": (r_crackle, "charge-ups y2/y4/full + arcing + sub"), "B": (crackle_b, "air rushing in + growing arcing (no whine)"),
                "C": (crackle_c, "laser charge-zap + growing arcing"), "D": (crackle_d, "charge_full, pitched well down")},
    "Lightning": {"A": (r_laser, "electric discharge / zap + arcing"), "B": (laser_b, "electric shocks + sparks"),
                  "C": (laser_c, "sci-fi laser shots, heavy"), "D": (laser_d, "raw high-voltage arcing")},
    "Siren": {"A": (lambda rng, v: siren_take("siren_civil", v, [1.0, 0.95, 1.0, 0.95][v % 4]), "civil-defence siren"),
              "B": (lambda rng, v: siren_take("siren_lazy", v, [1.0, 0.95, 1.0, 0.95][v % 4]), "slow lazy siren"),
              "C": (lambda rng, v: siren_take("siren_ww2", v, [1.0, 0.95, 1.0, 0.95][v % 4]), "air-raid (WW2) siren"),
              "D": (lambda rng, v: siren_take(["siren_scary", "siren_alarm"][v % 2], v, 1.0), "scary siren / alarm")},
    "OrbPick": {"A": (r_orb, "v3 soft synth energy hum"), "B": (orb_b, "recorded magical whoosh, short"),
                "C": (orb_c, "recorded airy sci-fi whoosh"), "D": (orb_d, "B + A's hum (hybrid)")},
    "TesterHit": {"A": (testerhit_a, "slapstick + wood + punch + heavy impact + ratchet (no drum)"),
                  "B": (testerhit_b, "recorded hammer smash + heavy impact"),
                  "C": (testerhit_c, "recorded crack on wood + heavy impact"),
                  "D": (testerhit_d, "real wooden mallet on metal + impact + ratchet spin")},
    "TesterRise": {"A": (r_testerrise, "ratchet gliding up + rising air"), "B": (testerrise_b, "recorded wind-tunnel rise"),
                   "C": (testerrise_c, "recorded whoosh riser"), "D": (testerrise_d, "big air rise (wind + whoosh riser)")},
    "TesterBell": {"A": (testerbell_a, "bell_ding"), "B": (testerbell_b, "bell_ring (short, bright)"),
                   "C": (testerbell_c, "bell rung three times"), "D": (testerbell_d, "big bell, long ring")},
    "TesterFail": {"A": (r_testerfail, "4-note trombone, stepping down"), "B": (testerfail_b, "one long trombone slide down"),
                   "C": (testerfail_c, "stock 'wah wah wah waaah' trombone"), "D": (testerfail_d, "stock comedic fail slide")},
}
KIND = {"PunchJab": "hit", "PunchCross": "hit", "PunchHook": "hit", "PunchFinisher": "hit", "Jump": "air",
        "DoubleJump": "air", "Dash": "air", "Land": "hit", "Crackle": "air", "Lightning": "air", "Siren": "tonal",
        "OrbPick": "tonal", "TesterHit": "hit", "TesterRise": "air", "TesterBell": "tonal", "TesterFail": "tonal"}
PUNCHES = ["PunchJab", "PunchCross", "PunchHook", "PunchFinisher"]
LOUD = PUNCHES + ["Land"]  # short hits: the limiter may take 6 dB to reach the level
WORDS = {
    "Punches": "the punch sounds like hitting a drum instead of a blunt punch",
    "Jump": "still sounds like a drum getting scratched", "DoubleJump": "still sounds like a drum getting scratched",
    "Dash": "still sounds like a drum getting scratched", "Land": "still sounds like a drum getting scratched",
    "Crackle": "the zap sounds very 8-bit and ai, and its a bit fuzzy ... might do better as stock sounds",
    "Lightning": "the zap sounds very 8-bit and ai, and its a bit fuzzy ... might do better as stock sounds",
    "Siren": "the alarm isnt very clear either",
    "OrbPick": "a bit too zippy ... softer and satisfying energy noise, since this sound will be quite reocurring",
    "TesterHit": "the hit could be a bit more flamboyant", "TesterRise": "the rise noise should ascend",
    "TesterBell": "a satisfying ding would be good on the win", "TesterFail": "the fail noises should descend",
}
KEPT = {"PunchSwing": "v2 ('woosh is better')", "Footstep": "v2 ('footsteps are better')", "Out": "v2",
        **{k: "v2 (merge, may be tuned later)" for k in ("Merge", "MergeRockNado", "MergeBananaNado", "MergeBananaFall",
                                                          "MergeFrostFall", "MergeTidalFall", "MergeBombNado")}}
V2 = B.ROOT / "listening" / "boss-your-friends-sfx-v2"
OUT = B.ROOT / "listening" / "boss-your-friends-sfx-v3"
OPT = OUT / "options"
LICENCE = ("VCSL + VSCO 2 CE samples: CC0 1.0 (Versilian Studios); Pixabay recordings: Pixabay Content License "
           "(free for commercial use, no attribution; author + page per file in sources); processing + "
           "arrangement: original (mouthmixer tools/byf_sfx_v3.py)")
VER, PREV = "v3", "v2"  # byf_sfx_v4 reuses render/pick/page/notes with these changed


def render(only):
    import json
    import byf_sfx_spec as SP
    OPT.mkdir(parents=True, exist_ok=True)
    op = OUT / "options.json"
    db = json.loads(op.read_text()) if op.exists() and only else {}
    for idx, (key, slot, where, _fn, nvar, family, _kind, target, _layers) in enumerate(B.K):
        if key not in OPTS or (only and key not in only):
            continue
        kind = KIND[key]
        allow = (6.0 if key in LOUD else 4.0) if kind == "hit" else 6.0
        db[key] = {"slot": slot or "NEW", "new_slot": slot is None, "plays_on": where, "family": family, "kind": kind,
                   "lufs_m_target": target, "options": {}}
        for L, (fn, what) in OPTS[key].items():
            B.USED.clear()
            raws = [fn(np.random.default_rng(9000 + 1000 * idx + 17 * v + ord(L)), v) for v in range(nvar)]
            reach = [B.lufs_m_max(B.finish(r, target, allow)) for r in raws]
            eff = min(target, min(reach) + 0.3)
            rows, sigs = [], []
            for v in range(nvar):
                y = B.finish(raws[v], eff, allow)
                name = f"{key}_{L}_{v + 1}"
                B.write_audio(y[None], OPT / f"{name}.ogg")
                m = B.measure(y, 300 if family in ("punch", "big", "boss", "tester", "merge") else 150)
                fl = B.flags(m, kind, family, key, target)
                if key in W.SMOOTH or key in ("Jump", "DoubleJump", "Dash", "Land"):
                    fl = [f for f in fl if not f.startswith("top")]
                sp, _ = SP.check(y.astype(np.float64))
                m.update({f"spec_{k}": val for k, val in sp.items()})
                m["flags"] = fl
                rows.append({"file": f"{name}.ogg", **m})
                sigs.append(y)
            pairs = [(i, j) for i in range(nvar) for j in range(i + 1, nvar)]
            distinct = all(B.env_corr(sigs[i], sigs[j]) < 0.97 or B.band_diff(sigs[i], sigs[j]) >= 1.0 for i, j in pairs)
            lv = [r["lufs_m_max"] for r in rows]
            db[key]["options"][L] = {"what": what or OPTS[PUNCHES[0]][L][1], "lufs_m_level": round(eff, 1),
                                     "variants": rows, "variants_distinct": distinct,
                                     "variant_lufs_spread": round(max(lv) - min(lv), 2),
                                     "sources": sorted(B.USED) or ["own synthesis"]}
            sp = rows[0]
            print(f"{key:13s} {L} lvl {eff:6.1f} cen {np.mean([r['centroid_hz'] for r in rows]):5.0f} "
                  f"line {max(r['spec_line'] for r in rows):.2f} ring {max(r['spec_ring'] for r in rows):3d} "
                  f"flut {max(r['spec_flut'] for r in rows):.2f} pitch {np.mean([r['spec_pitch'] for r in rows]):6.1f} "
                  f"build {np.mean([r['spec_build'] for r in rows]):6.1f} sec {np.mean([r['seconds'] for r in rows]):.2f} "
                  f"{'' if distinct else 'SAME '}{'; '.join(sorted({f for r in rows for f in r['flags']}))}", flush=True)
    order = [k[0] for k in B.K]
    db = {k: db[k] for k in order if k in db}
    op.write_text(json.dumps(db, indent=1, default=float))
    return db


def pick(picks):
    """Write the chosen option of each key as the normal <Key>_<n>.ogg + its info.json row (v1-style)."""
    import json
    import shutil
    db = json.loads((OUT / "options.json").read_text())
    ip = OUT / "info.json"
    info = json.loads(ip.read_text()) if ip.exists() else {}
    for key, (L, who) in picks.items():
        o = db[key]["options"][L]
        rows = []
        for r in o["variants"]:
            n = r["file"].split("_")[-1]
            shutil.copy2(OPT / r["file"], OUT / f"{key}_{n}")
            rows.append({**r, "file": f"{key}_{n}"})
        lv = [r["lufs_m_max"] for r in rows]
        info[key] = {"lufs_m_level": o["lufs_m_level"], **{k: db[key][k] for k in ("slot", "new_slot", "plays_on",
                                                                                     "family", "kind", "lufs_m_target")},
                     "layers": o["what"], "variants": rows, "variants_distinct": o["variants_distinct"], "hit_at_s": 0.0,
                     "variant_lufs_spread": round(max(lv) - min(lv), 2), "sources": o["sources"],
                     VER: f"REDONE with options: option {L} picked ({who})", "licence": LICENCE}
    order = [k[0] for k in B.K]
    info = {k: info[k] for k in order if k in info}
    ip.write_text(json.dumps(info, indent=1, default=float))


def kept():
    """Every key that is not redone: the v2 file byte for byte + its v2 info row."""
    import json
    import shutil
    v2 = json.loads((V2 / "info.json").read_text())
    ip = OUT / "info.json"
    info = json.loads(ip.read_text()) if ip.exists() else {}
    for key in v2:
        if key in OPTS:
            continue
        for r in v2[key]["variants"]:
            shutil.copy2(V2 / r["file"], OUT / r["file"])
        info[key] = {**v2[key], "v3": "kept: v2 file unchanged (" + KEPT.get(key, "not named in the v2 notes") + ")"}
    ip.write_text(json.dumps(info, indent=1, default=float))


def page(db):
    import html as H
    import json
    sec = []
    groups = [("Punches", PUNCHES)] if PUNCHES[0] in OPTS else []
    groups += [(k, [k]) for k in OPTS if k not in PUNCHES]
    for title, keys in groups:
        cells = []
        letters = list(db[keys[0]]["options"])
        for L in letters:
            if title == "Punches":
                seq = []
                for i, k in enumerate(keys):
                    seq += [[f"PunchSwing_{i + 1}.ogg", 40], [f"options/{k}_{L}_1.ogg", 500]]
                seq += [[f"PunchSwing_5.ogg", 40], [f"options/PunchJab_{L}_2.ogg", 300]]
            else:
                seq = [[f"options/{r['file']}", 450] for r in db[keys[0]]["options"][L]["variants"]][:4]
            what = db[keys[0]]["options"][L]["what"]
            cells.append(f"""<div class=opt><button onclick="playSeq({H.escape(json.dumps(seq))}, this)">&#9654; {L}</button>
<div class=w2>{H.escape(what)}</div></div>""")
        radios = " ".join(f'<label><input type=radio name="{title}" value={v}> {v}</label>' for v in letters) + \
            f' <label><input type=radio name="{title}" value=none> none</label>'
        n = len(db[keys[0]]["options"][letters[0]]["variants"])
        hint = ("each plays the combo: swing + jab, cross, hook, finisher, then a 2nd jab" if title == "Punches"
                else f"each plays {min(n, 4)} takes")
        sec.append(f"""<section><h2>{H.escape(title if title != 'Punches' else 'Punches (Jab, Cross, Hook, Finisher: one pick for all four)')}</h2>
<p class=w>You said: &ldquo;{H.escape(WORDS[title])}&rdquo; <span class=m>&middot; {hint}</span></p>
<div class=row>{''.join(cells)}</div>
<div class=pk data-t="{H.escape(title)}">Pick: {radios}<input class=note placeholder="note (optional)"></div></section>""")
    kept_txt = ", ".join(f"{k} ({v})" for k, v in KEPT.items())
    out = f"""<!doctype html><meta charset=utf-8><title>BYF sound effects {VER}: pick an option</title>
<style>body{{font:15px system-ui;max-width:860px;margin:24px auto;padding:0 12px}}section{{border-top:1px solid #ccc;padding:8px 0}}
h2{{font-size:16px;margin:4px 0}}.m{{color:#666;font-size:12px}}.w{{color:#555;font-style:italic;margin:2px 0}}
.row{{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin:6px 0}}.opt button{{font-size:15px;width:100%}}
.w2{{font-size:12px;color:#444;margin-top:2px}}.note{{width:100%;margin-top:4px}}</style>
<h1>Boss Your Friends: sound effects {VER} (options)</h1>
<p>Your notes on {PREV}, redone as options. Headphones, game volume. Play each letter, pick the best one
(or none), add a note if you like, then press <b>copy my notes</b> and paste them to Claude.</p>
{''.join(sec)}
<section><h2>Kept from {PREV}</h2><p class=m>{H.escape(kept_txt)}</p></section>
<p><button onclick=copyNotes()>copy my notes</button> <span id=done></span></p>
<p class=m>Numbers, sources and licences: options.json, info.json and notes.md in this folder.</p>
<script>
let busy=false;
async function playSeq(items, btn){{ if(busy) return; busy=true; btn.disabled=true;
 for(const [f,gap] of items){{ const a=new Audio(f); await new Promise(r=>{{a.onended=r;a.onerror=r;a.play().catch(r);}});
  await new Promise(r=>setTimeout(r,gap)); }} busy=false; btn.disabled=false; }}
function copyNotes(){{ const out=[]; document.querySelectorAll('.pk').forEach(p=>{{ const c=p.querySelector('input[type=radio]:checked');
 const n=p.querySelector('.note'); out.push(p.dataset.t+': '+(c?c.value:'-')+(n.value?' ('+n.value+')':'')); }});
 navigator.clipboard.writeText('BYF SFX {VER} picks\\n'+out.join('\\n')).then(()=>document.getElementById('done').textContent='copied'); }}
</script>"""
    (OUT / "index.html").write_text(out, encoding="utf-8")


def notes(db):
    """notes.md: what each option is, its numbers and every source with its licence."""
    lines = [f"# BYF sound effects {VER}: options", "",
             f"Redo of the keys the user sent back after {PREV}, as options per key (the user: 'give me like a bunch of",
             f"options, so then I'll just pick the best one'). Pick with `python tools/byf_sfx_{VER}.py --pick Key=B ...`;",
             "until then each key's normal files are option A (a default, not the user's pick).", "",
             "Licences: " + LICENCE + ".", "",
             "Checks per file (tools/byf_sfx_spec.py): line = share of frames with a narrow tonal peak (whistle, bell, beep),",
             "ring = ms of a stable low peak (a drum skin), flut = 12-60 Hz flutter (scratch, buzz), pitch/build = direction.", ""]
    stock = set()
    for key, k in db.items():
        lines.append(f"## {key} (target {k['lufs_m_target']} LUFS-M)")
        for L, o in k["options"].items():
            v = o["variants"]
            lines.append(f"- **{L}** {o['what']}: level {o['lufs_m_level']}, line max {max(r['spec_line'] for r in v)}, "
                         f"ring max {max(r['spec_ring'] for r in v)} ms, flut max {max(r['spec_flut'] for r in v)}, "
                         f"centroid {int(np.mean([r['centroid_hz'] for r in v]))} Hz; flags: "
                         f"{'; '.join(sorted({f for r in v for f in r['flags']})) or 'none'}")
            lines.append(f"  - sources: {'; '.join(o['sources'])}")
            stock |= {x for x in o["sources"] if x.startswith("Pixabay")}
        lines.append("")
    lines += ["## Stock recordings used (Pixabay Content License: free for commercial use, no attribution required)", ""]
    lines += [f"- {x}" for x in sorted(stock)]
    (OUT / "notes.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    import json
    args = sys.argv[1:]
    if args and args[0] == "--pick":  # --pick PunchJab=B Siren=C ...  (Punches=X sets all four)
        P_ = {}
        for a in args[1:]:
            k, L = a.split("=")
            for kk in (PUNCHES if k == "Punches" else [k]):
                P_[kk] = (L, "user")
        pick(P_)
    elif args and args[0] == "--page":
        page(json.loads((OUT / "options.json").read_text()))
        notes(json.loads((OUT / "options.json").read_text()))
    else:
        d = render(set(args))
        if not args:
            kept()
            pick({k: ("A", "default until the user picks") for k in OPTS})
        page(json.loads((OUT / "options.json").read_text()))
        notes(json.loads((OUT / "options.json").read_text()))
