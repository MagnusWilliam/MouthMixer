"""The Blocks studio's API (one screen: record parts with your mouth over a reference, build the song from blocks).

Everything plays live in the page; the server only supplies what the page can't make itself:
- sounds: one rendered note per (sound, pitch, velocity layer) from MouthMixer's own instruments, cached on disk, so the
  page plays real instruments instantly while you edit;
- the reference songs' separated parts (mono, 22 kHz: for timing and feel, light enough to keep a dozen in memory);
- projects (JSON, saved as you work);
- turning a recording into notes: drum hits for a drum layer (every hit is that layer's drum, nothing to guess), or
  sung / hummed notes for an instrument;
- MIDI import (keep a melody or drums you already have) and export (for FL Studio).
"""

from __future__ import annotations

import io
import json
import re
import threading
from pathlib import Path

import numpy as np
from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, Response

from .. import config

STATIC = Path(__file__).parent / "static"
SR = 44100

# drum sounds: a kit and the General MIDI note it plays; a drum layer is one of these
KITS = {"kit:ptt": "Live kit (Pull the Trigger)", "kit:cyn": "Night kit (Color Your Night)", "kit:unruly": "Punchy kit",
        "kit:muldjord": "Room kit", "kit:cozy": "Cozy kit (room kit + claps, woodblock, shakers, bells)","kit:break": "Breakbeat kit (tight steel snare)", "kit:band": "Band kit (warm maple snare)",
        "kit:disco": "Disco kit (deep birch snare)", "kit:chip": "8-bit kit (retro game)",
        "edrum:808": "808 (electronic, deep boom)", "edrum:house": "House (909-style, punchy)", "edrum:lofi": "Lo-fi (dusty electronic)"}
DRUMS = {36: "Kick", 38: "Snare", 40: "Rimshot", 39: "Clap", 37: "Side stick", 42: "Hi-hat", 46: "Open hi-hat",
         51: "Ride", 49: "Crash", 50: "Tom high", 47: "Tom mid", 45: "Tom low",
         # hand percussion (Cozy kit)
         76: "Woodblock", 77: "Log drum", 75: "Claves", 70: "Shaker hit", 69: "Shaker shake", 82: "Small shaker",
         54: "Tambourine", 81: "Triangle", 83: "Sleigh bells", 56: "Cowbell"}
# instruments: key -> (name, family, low, high)
INSTRUMENTS = {
    "sfz:piano@cyn": ("Grand piano", "keys", 21, 108), "synth:epiano_cyn": ("Electric piano (FM)", "keys", 28, 100),
    "sfz:rhodes": ("Rhodes", "keys", 28, 103), "synth:organ_cyn@cyn": ("Organ", "keys", 36, 96),
    "sfz:rhodes_tape": ("Rhodes (tape, warm)", "keys", 28, 103), "sfz:piano_old": ("Old piano (detuned)", "keys", 21, 108),
    "sfz:piano_radio": ("Radio piano (lo-fi)", "keys", 21, 108), "sfz:piano_prepared": ("Prepared piano", "keys", 21, 108),
    "ekey:wurli": ("Wurlitzer (gritty e-piano)", "keys", 36, 96), "ekey:clav": ("Clavinet (funky)", "keys", 36, 84),
    "ekey:celesta": ("Celesta", "keys", 60, 108), "ekey:musicbox": ("Music box", "keys", 60, 108),
    "ekey:toy": ("Toy piano", "keys", 55, 100), "ekey:vibes": ("Vibraphone", "keys", 53, 89), "ekey:bells": ("Bells (FM)", "keys", 48, 96),
    "synth:organ_jazz": ("Jazz organ", "keys", 36, 96), "synth:organ_gospel": ("Gospel organ", "keys", 36, 96),
    "synth:organ_rock": ("Rock organ (driven)", "keys", 36, 96), "synth:organ_soft": ("Soft organ", "keys", 36, 96),
    "sfz:bass_finger@ptt": ("Bass (fingered)", "bass", 23, 64), "sfz:bass_stac": ("Bass (short)", "bass", 23, 64),
    "sfz:swagbass": ("Bass (round)", "bass", 28, 64), "synth:sub_bass": ("Synth bass", "bass", 24, 60),
    "sfz:tenor_sax@ptt": ("Tenor sax", "horns", 44, 75), "sfz:trumpet_ff@ptt": ("Trumpet (bright)", "horns", 52, 86),
    "sfz:trombone": ("Trombone", "horns", 34, 72), "sfz:horn": ("French horn", "horns", 34, 77),
    "sfz:flute": ("Flute", "winds", 60, 96), "sfz:violins": ("Violins", "strings", 55, 100),
    "sfz:violins_spic@ptt": ("Violins (short)", "strings", 55, 100), "sfz:cellos": ("Cellos", "strings", 36, 76),
    "sfz:cellos_spic@ptt": ("Cellos (short)", "strings", 36, 76), "sfz:harp": ("Harp", "strings", 24, 103),
    "sfz:hollow_dry": ("Clean guitar", "guitar", 40, 86), "sfz:gtr_combo": ("Twangy guitar", "guitar", 40, 86),
    "sfz:egtr_drive": ("Driven guitar", "guitar", 40, 86), "synth:saw_lead": ("Synth lead", "synth", 36, 96),
    "synth:pluck": ("Synth pluck", "synth", 36, 96), "synth:super_pad": ("Synth pad", "synth", 36, 96),
    "synth:vocal_guide": ("Guide voice", "voice", 45, 84),
    # cozy-game instruments (FreePats + VCSL, CC0)
    "sfz:marimba": ("Marimba", "mallets", 45, 96), "sfz:xylophone": ("Xylophone (soft)", "mallets", 65, 108),
    "sfz:xylophone_hard": ("Xylophone (hard)", "mallets", 65, 108), "sfz:glockenspiel": ("Glockenspiel", "mallets", 79, 108),
    "sfz:vibraphone": ("Vibraphone (real)", "mallets", 53, 89), "sfz:kalimba": ("Kalimba", "mallets", 47, 84),
    "sfz:hand_chimes": ("Hand chimes", "mallets", 57, 89), "sfz:ukulele": ("Ukulele", "guitar", 58, 84),
    "gtr:sfz:ukulele": ("Ukulele (strummed)", "guitar", 58, 84), "sfz:acoustic_guitar": ("Acoustic guitar", "guitar", 40, 86),
    "sfz:folk_harp": ("Folk harp", "strings", 34, 92), "sfz:violins_pizz": ("Violins (pizzicato)", "strings", 55, 100),
    "sfz:accordion": ("Accordion", "winds", 47, 91), "sfz:clarinet": ("Clarinet", "winds", 50, 91),
    "sfz:recorder": ("Recorder", "winds", 72, 98), "sfz:soprano_recorder": ("Recorder (baroque)", "winds", 72, 98),
    "sfz:ocarina": ("Ocarina", "winds", 69, 93), "sfz:harmonica": ("Harmonica", "winds", 60, 96),
    "sfz:oboe": ("Oboe", "winds", 58, 91), "sfz:bassoon": ("Bassoon", "winds", 34, 72),
    "sfz:bassoon_stac": ("Bassoon (short)", "winds", 34, 72), "sfz:clarinet_stac": ("Clarinet (short)", "winds", 50, 91),
    "sfz:tuba": ("Tuba", "horns", 28, 58), "sfz:tuba_stac": ("Tuba (short, oom-pah)", "horns", 28, 58),
    "sfz:celesta_real": ("Celesta (real)", "mallets", 60, 108), "sfz:strings_pizz": ("Strings (pizzicato, all)", "strings", 28, 96),
    "sfz:celli_pizz": ("Cellos (pizzicato)", "strings", 36, 76), "sfz:basses_pizz": ("Basses (pizzicato)", "bass", 28, 60),
}
_lock = threading.Lock()


def root() -> Path:
    p = config.home() / "blocks"
    for d in ("projects", "samples", "refs", "audio", "backups"):
        (p / d).mkdir(parents=True, exist_ok=True)
    return p


def _safe(name: str) -> str:
    s = re.sub(r"[^A-Za-z0-9 _-]", "", name).strip()
    if not s:
        raise HTTPException(400, "Give the song a name (letters and numbers).")
    return s


def _wav(x: np.ndarray, sr: int) -> bytes:
    import soundfile as sf

    b = io.BytesIO()
    sf.write(b, x.T if x.ndim == 2 else x, sr, format="WAV", subtype="PCM_16")
    return b.getvalue()


def electronic_drum(style: str, note: int, vel: int, sr: int = SR) -> np.ndarray:
    """Synthesized drum machines (no samples): '808' long sine booms and soft noise, 'house' a punchy 909-style kit
    with a clicky kick and metallic hats, 'lofi' the 808 darker and grainier. One hit, stereo."""
    from scipy.signal import butter, sosfilt

    rng = np.random.default_rng(note * 7 + vel)
    hp = lambda x, f: sosfilt(butter(2, f, "highpass", fs=sr, output="sos"), x)
    lp = lambda x, f: sosfilt(butter(2, f, "lowpass", fs=sr, output="sos"), x)
    bp = lambda x, lo, hi: sosfilt(butter(2, [lo, hi], "bandpass", fs=sr, output="sos"), x)
    T = lambda d: np.arange(int(d * sr)) / sr
    noise = lambda n: rng.uniform(-1, 1, n)

    def sweep(t, f0, f1, k):  # a sine falling from f1 to f0
        f = f0 + (f1 - f0) * np.exp(-t * k)
        return np.sin(2 * np.pi * np.cumsum(f) / sr)

    def metal(t):  # six detuned square waves: the classic drum-machine cymbal
        return sum(np.sign(np.sin(2 * np.pi * f * t)) for f in (205.3, 304.4, 369.6, 522.7, 540.0, 800.0)) / 6

    house = style == "house"
    if note in (35, 36):  # kick
        if house:
            t = T(0.45); y = np.tanh(2.2 * sweep(t, 52, 230, 38) * np.exp(-t * 8)) + 0.35 * hp(noise(len(t)), 2000) * np.exp(-t * 300)
        else:
            t = T(1.1); y = sweep(t, 47, 140, 22) * np.exp(-t * 3.2) + 0.08 * noise(len(t)) * np.exp(-t * 400)
    elif note in (38,):  # snare
        t = T(0.35)
        tone = (np.sin(2 * np.pi * 185 * t) + 0.6 * np.sin(2 * np.pi * 330 * t)) * np.exp(-t * (28 if house else 20))
        y = (0.5 if house else 0.6) * tone + (0.9 if house else 0.6) * hp(noise(len(t)), 1800) * np.exp(-t * (16 if house else 18))
    elif note in (37, 40):  # side stick / rimshot
        t = T(0.12); y = np.sin(2 * np.pi * 1700 * t) * np.exp(-t * 90) + 0.4 * bp(noise(len(t)), 2000, 6000) * np.exp(-t * 120)
    elif note == 39:  # clap: three quick bursts, then a short tail
        t = T(0.4); env = sum(np.exp(-np.clip(t - d, 0, None) * 180) * (t >= d) for d in (0, 0.011, 0.022)) * 0.6 + np.exp(-t * 11) * (t >= 0.03)
        y = bp(noise(len(t)), 900, 2600) * env
    elif note in (42, 44):  # closed hat
        t = T(0.12); y = hp(metal(t) if house else noise(len(t)), 7000) * np.exp(-t * (55 if house else 45))
    elif note == 46:  # open hat
        t = T(0.6); y = hp(metal(t) if house else noise(len(t)), 6500) * np.exp(-t * 7)
    elif note == 51:  # ride
        t = T(1.2); y = hp(0.7 * metal(t) + 0.3 * noise(len(t)), 3500) * np.exp(-t * 3)
    elif note == 49:  # crash
        t = T(1.8); y = hp(noise(len(t)) + 0.4 * metal(t), 3000) * np.exp(-t * 2.3)
    else:  # toms: a falling sine
        f0 = {50: 200, 48: 170, 47: 145, 45: 115, 43: 95, 41: 80}.get(note, 130)
        t = T(0.6); y = sweep(t, f0, f0 * 1.7, 12) * np.exp(-t * 6.5)
    if style == "lofi":  # darker, grainy, a little saturated
        y = lp(np.tanh(1.6 * y), 5500)
        y = np.round(y * 64) / 64 + 0.004 * noise(len(y))
    y = y / (np.abs(y).max() + 1e-9) * (0.25 + 0.75 * vel / 127)
    fade = min(len(y), int(0.004 * sr))
    y[-fade:] *= np.linspace(1, 0, fade)
    return np.stack([y, y]).astype(np.float32)


def persona_kits() -> dict:
    """Kits matched to the references (tools/persona_kits.py): {"pkit:<slug>": {"name", "map": {note: kit}}}."""
    p = root() / "persona_kits.json"
    if not p.exists():
        return {}
    fix = lambda t: t.replace("I Ll ", "I'll ").replace("It S ", "It's ").replace("Moon S ", "Moon's ").replace(" P3R", " (P3R)")
    return {f"pkit:{slug}": {"name": fix(k["title"]) + (" (rough match)" if k.get("rough") else ""), "map": k["map"]}
            for slug, k in json.loads(p.read_text()).items()}


def synth_key(kind: str, pitch: int, vel: int, sr: int = SR, dur: float = 2.6) -> np.ndarray:
    """Synthesized keyboards: struck bars and tines (celesta, music box, toy piano, vibraphone), FM bells, and the funk
    keys (Wurlitzer: a tine with odd harmonics and some grit; Clavinet: a bright plucked string through a closing
    filter). One note, stereo."""
    from scipy.signal import butter, sosfilt

    t = np.arange(int(dur * sr)) / sr
    f = 440.0 * 2 ** ((pitch - 69) / 12)
    v = vel / 127
    w = lambda m: np.sin(2 * np.pi * f * m * t)
    rng = np.random.default_rng(pitch * 3 + vel)
    if kind == "celesta":
        y = w(1) * np.exp(-t * 2.2) + 0.25 * w(4) * np.exp(-t * 14) + 0.12 * w(2.02) * np.exp(-t * 6)
    elif kind == "musicbox":  # metal tines: inharmonic partials, the high ones gone fast
        y = w(1) * np.exp(-t * 1.6) + 0.45 * w(2.76) * np.exp(-t * 7) + 0.18 * w(5.4) * np.exp(-t * 14)
    elif kind == "toy":
        y = (w(1) + 0.6 * w(2.71) * np.exp(-t * 5) + 0.3 * w(4.95) * np.exp(-t * 11)) * np.exp(-t * 3.2) * (1 + 0.004 * w(0.0))
    elif kind == "vibes":  # a bar with the motor's tremolo
        y = (w(1) + 0.18 * w(4) * np.exp(-t * 8)) * np.exp(-t * 0.9) * (1 - 0.35 * (0.5 + 0.5 * np.sin(2 * np.pi * 5.5 * t)))
    elif kind == "bells":  # FM: the brightness rings away
        idx = 4.5 * np.exp(-t * 2.5) * (0.6 + 0.4 * v)
        y = np.sin(2 * np.pi * f * t + idx * np.sin(2 * np.pi * 4.007 * f * t)) * np.exp(-t * 1.3)  # 1:4 keeps the pitch (3.5 put it an octave low)
    elif kind == "wurli":
        ph = 2 * np.pi * f * t
        y = np.tanh((1.2 + 1.3 * v) * (np.sin(ph + 1.2 * np.exp(-t * 6) * np.sin(ph)) + 0.25 * np.sin(3 * ph) * np.exp(-t * 3))) * np.exp(-t * 0.9)
    elif kind == "clav":
        saw = 2 * ((f * t) % 1) - 1
        pulse = np.sign(np.sin(2 * np.pi * f * t) - 0.5)
        x = 0.6 * saw + 0.4 * pulse
        cut = 600 + (5000 + 4000 * v) * np.exp(-t * 9)  # a filter that closes as the note dies
        y = np.zeros_like(x); lo = 0.0
        a = 1 - np.exp(-2 * np.pi * cut / sr)
        for i in range(len(x)):
            lo += a[i] * (x[i] - lo); y[i] = lo
        y = y * np.exp(-t * 2.6)
    else:
        y = w(1) * np.exp(-t * 2)
    att = np.minimum(1, t / 0.003)
    y = y * att + 0.02 * rng.uniform(-1, 1, len(t)) * np.exp(-t * 300) * (kind in ("celesta", "musicbox", "toy", "vibes"))
    if kind != "clav":
        y = sosfilt(butter(1, 30, "highpass", fs=sr, output="sos"), y)
    y = y / (np.abs(y).max() + 1e-9) * (0.3 + 0.7 * v)
    return np.stack([y, y]).astype(np.float32)


def render_sample(sound: str, pitch: int, vel: int) -> Path:
    if sound.startswith("pkit:"):  # a matched kit: each drum comes from the kit whose sound was closest
        k = persona_kits().get(sound)
        if not k:
            raise HTTPException(404, "unknown kit")
        return render_sample(k["map"].get(str(pitch), k["map"].get("38", "kit:ptt")), pitch, vel)
    """One note (or drum hit) as a WAV, rendered once and kept."""
    tag = re.sub(r"[^A-Za-z0-9]", "_", f"{sound}_{pitch}_{vel}")
    out = root() / "samples" / f"{tag}.wav"
    if out.exists():
        return out
    from ..arrange import instruments as I
    from ..arrange import styles  # noqa: F401
    from ..studio import refkit as K

    with _lock:
        if out.exists():
            return out
        rng = np.random.default_rng(pitch * 131 + vel)
        if sound.startswith("edrum:"):
            y = electronic_drum(sound.split(":", 1)[1], pitch, vel)
        elif sound.startswith("ekey:"):
            y = synth_key(sound.split(":", 1)[1], pitch, vel)
        elif sound.startswith("kit:"):
            y = I.render(sound, [(0.0, 0.2, pitch, vel)], 1.6, rng)
        else:
            y = I.render(K.register(sound), [(0.0, 2.6, pitch, vel)], 3.4, rng)  # long enough to hold most notes
        y = np.asarray(y, np.float32)
        if y.ndim == 1:
            y = np.stack([y, y])
        nz = np.nonzero(np.abs(y).max(axis=0) > 1e-4)[0]
        y = y[:, : (nz[-1] + 64) if len(nz) else 64]
        pk = float(np.abs(y).max()) or 1.0
        y = y / max(pk, 1.0)  # never over full scale; quieter notes keep their level
        tmp = out.with_suffix(".part")
        tmp.write_bytes(_wav(y, SR))
        tmp.replace(out)  # never a half-written file for the page to read
    return out


def backup(p: Path, every_s: int = 180, keep: int = 40) -> None:
    """Before a save replaces a song: copy it aside if the newest backup is a few minutes old (so the backups span the
    session, not the last few seconds), keeping the newest `keep`."""
    import shutil
    import time

    d = root() / "backups" / p.stem
    d.mkdir(parents=True, exist_ok=True)
    have = sorted(d.glob("*.json"))
    if have and time.time() - have[-1].stat().st_mtime < every_s:
        return
    shutil.copy2(p, d / (time.strftime("%Y%m%d-%H%M%S") + ".json"))
    for old in sorted(d.glob("*.json"))[:-keep]:
        old.unlink()


def references() -> list[dict]:
    """Dissected songs that have separated parts and a beat grid."""
    out = []
    an = config.home() / "analysis"
    for d in sorted(an.glob("*")) if an.exists() else []:
        q = d / "quick.json"
        if not (q.exists() and (d / "stems_sw").exists()):
            continue
        try:
            j = json.loads(q.read_text())
        except Exception:
            continue
        if not j.get("beats_s"):
            continue
        stems = [{"id": f"sw/{p.stem}", "name": p.stem.capitalize()} for p in sorted((d / "stems_sw").glob("*.wav"))]
        stems += [{"id": f"drums/{m.group(1)}", "name": f"Drum: {m.group(1)}"} for p in sorted((d / "drumsep").glob("*.wav"))
                  if (m := re.search(r"\((\w+)\)", p.name))]
        mega = next((p for p in (d / "mega_full").glob("*") if p.is_dir()), None)
        skip = ("vocal", "drum", "kick", "snare", "toms", "hh", "bass", "other")
        for n, lvl in j.get("inventory", [])[:24]:
            if mega and lvl > -26 and not any(k in n for k in skip) and (mega / f"{n}.wav").exists():
                stems.append({"id": f"mega/{n}", "name": n.replace("-", " ").capitalize()})
        if mega and (mega / "lead-vocal.wav").exists() and (mega / "back-vocal.wav").exists():
            stems += [{"id": "vox/lead", "name": "Lead vocal"}, {"id": "vox/backing", "name": "Backing vocals (all)"},
                      {"id": "vox/harmonies", "name": "Backing: harmonies (with the lead)"},
                      {"id": "vox/adlibs", "name": "Backing: ad-libs / calls (between lines)"}]
        bt = j["beats_s"]
        first = int(j.get("first_bar_beat", 0))
        title = re.sub(r"\s+", " ", d.name.replace("-", " ")).title()
        import soundfile as _sf

        try:
            dur = _sf.info(str(d / "in" / "mix.wav")).duration
        except Exception:
            dur = float(bt[-1])
        n_bars = int(np.ceil((dur - float(bt[first])) / (4 * 60 / float(j["bpm"]))))
        out.append({"slug": d.name, "title": title, "bpm": round(float(j["bpm"]), 2), "downbeat_s": float(bt[first]), "bars": n_bars,
                    "tempo_question": bool(j.get("tempo_question")), "stems": stems})
    return out


def ref_audio(slug: str, stem: str) -> Path:
    """A reference part as mono 22 kHz OGG (light to keep many in memory; plenty for timing and feel)."""
    d = config.home() / "analysis" / slug
    kind, name = stem.split("/", 1)
    if kind == "sw":
        src = d / "stems_sw" / f"{name}.wav"
    elif kind == "drums":
        src = next((d / "drumsep").glob(f"*({name})*.wav"), None)
    elif kind == "mega":
        mega = next((p for p in (d / "mega_full").glob("*") if p.is_dir()), None)
        src = mega / f"{name}.wav" if mega else None
    elif kind == "mix":
        src = d / "in" / "mix.wav"
    elif kind == "vox":
        return vocal_part(slug, name)
    else:
        src = None
    if not src or not Path(src).exists():
        raise HTTPException(404, "no such part")
    out = root() / "refs" / slug / f"{kind}_{name}.ogg"
    if out.exists():
        return out
    import librosa
    import soundfile as sf

    out.parent.mkdir(parents=True, exist_ok=True)
    y, _ = librosa.load(str(src), sr=22050, mono=True)
    with sf.SoundFile(str(out), "w", 22050, 1, format="OGG", subtype="VORBIS") as f:
        for i in range(0, len(y), 32768):
            f.write(y[i:i + 32768])
    return out


FRIENDLY = {"wind": "sax / woodwinds", "brass": "brass", "trumpet": "trumpet", "trombone": "trombone", "saxophone": "sax",
            "strings": "strings", "bowed_strings": "strings", "violin": "violins", "viola": "violas", "cello": "cellos",
            "double-bass": "double bass", "keys": "keys", "piano": "piano", "digital-piano": "electric piano",
            "organ": "organ", "synth": "synth", "pad": "synth pad", "electric-guitar": "electric guitar",
            "acoustic-guitar": "acoustic guitar", "guitar": "guitar", "flute": "flute", "harp": "harp", "bells": "bells",
            "back-vocal": "backing vocals", "vocal": "vocals", "lead-vocal": "lead vocal", "percussion": "percussion",
            "fx": "sound effects", "choir": "choir", "mallets": "mallets", "accordion": "accordion"}


def contents(slug: str) -> dict:
    """What each main part of a reference probably holds: every finer separated part (53-stem model) goes to the main
    part it overlaps most (the same audio, so their waveforms line up), loudest first. Cached per song."""
    out_p = root() / "refs" / slug / "contents.json"
    if out_p.exists():
        return json.loads(out_p.read_text())
    import librosa

    d = config.home() / "analysis" / slug
    mega = next((p for p in (d / "mega_full").glob("*") if p.is_dir()), None)
    q = json.loads((d / "quick.json").read_text())
    sr = 8000
    main = {p.stem: librosa.load(str(p), sr=sr, mono=True)[0] for p in (d / "stems_sw").glob("*.wav") if p.stem not in ("drums",)}
    for k in main:
        main[k] = main[k] / (np.linalg.norm(main[k]) + 1e-9)
    found: dict[str, list] = {k: [] for k in main}
    skip = ("kick", "snare", "toms", "hh", "drum", "cymbal", "ride", "crash")
    for n, lvl in q.get("inventory", []):
        if lvl < -32 or any(k in n for k in skip) or not mega or not (mega / f"{n}.wav").exists():
            continue
        x = librosa.load(str(mega / f"{n}.wav"), sr=sr, mono=True)[0]
        x = x / (np.linalg.norm(x) + 1e-9)
        best = max(main, key=lambda k: float(np.dot(x[: len(main[k])], main[k][: len(x)])))
        name = FRIENDLY.get(n, n.replace("-", " "))
        if name not in found[best]:
            found[best].append(name)
    res = {f"sw/{k}": v[:5] for k, v in found.items() if v}
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(res))
    return res


def vocal_part(slug: str, name: str) -> Path:
    """The vocals, one step finer than the separator: the lead; all backing vocals; and the backing split by when it
    happens: 'harmonies' while the lead sings, 'ad-libs / calls' in the gaps between the lead's lines (50 ms frames,
    the lead counted as singing a little before and after each phrase, 30 ms fades at the cuts)."""
    out = root() / "refs" / slug / f"vox_{name}.ogg"
    if out.exists():
        return out
    import librosa
    import soundfile as sf
    from scipy.ndimage import binary_dilation, uniform_filter1d

    d = config.home() / "analysis" / slug
    mega = next((p for p in (d / "mega_full").glob("*") if p.is_dir()), None)
    if not mega:
        raise HTTPException(404, "no separated vocals for this song")
    sr = 22050
    lead = librosa.load(str(mega / "lead-vocal.wav"), sr=sr, mono=True)[0]
    back = librosa.load(str(mega / "back-vocal.wav"), sr=sr, mono=True)[0]
    n = min(len(lead), len(back))
    lead, back = lead[:n], back[:n]
    if name == "lead":
        y = lead
    elif name == "backing":
        y = back
    else:
        hop = int(0.05 * sr)
        f = n // hop
        rms = np.sqrt(np.mean(lead[: f * hop].reshape(f, hop) ** 2, axis=1)) + 1e-9
        singing = 20 * np.log10(rms / rms.max()) > -32
        singing = binary_dilation(singing, iterations=3)  # 150 ms either side: breaths inside a phrase still count
        m = np.repeat(singing.astype(float), hop)
        m = np.pad(m, (0, n - len(m)), mode="edge")
        m = uniform_filter1d(m, int(0.03 * sr))  # 30 ms fades at the cuts
        y = back * (m if name == "harmonies" else 1 - m)
    out.parent.mkdir(parents=True, exist_ok=True)
    with sf.SoundFile(str(out), "w", sr, 1, format="OGG", subtype="VORBIS") as fh:
        for i in range(0, len(y), 32768):
            fh.write(y[i:i + 32768].astype(np.float32))
    return out


def envelope(slug: str, stem: str) -> dict:
    """A part's loudness every 50 ms (dB under its loudest moment, floored at -60), for drawing where it plays."""
    kind, name = stem.split("/", 1)
    out = root() / "refs" / slug / f"{kind}_{name}.env.json"
    if out.exists():
        return json.loads(out.read_text())
    import soundfile as sf

    y, sr = sf.read(ref_audio(slug, stem))
    hop = int(0.05 * sr)
    n = len(y) // hop
    rms = np.sqrt(np.mean(y[: n * hop].reshape(n, hop) ** 2, axis=1)) + 1e-9
    db = np.clip(20 * np.log10(rms / rms.max()), -60, 0)
    res = {"hop": 0.05, "db": [int(round(v)) for v in db]}
    out.write_text(json.dumps(res))
    return res


def transcribe(y: np.ndarray, sr: int, mode: str) -> list[list[float]]:
    """A recording -> notes, times in seconds from the recording's first sample.
    drum: [t, velocity]   pitch: [t, duration, midi (float), velocity]"""
    from ..analysis import beatbox as BB

    if mode == "drum":
        on = BB.onsets(y, sr)
        if not len(on):
            return []
        pk = np.array([float(np.max(np.abs(y[int(t * sr):int((t + 0.05) * sr)]), initial=0.0)) for t in on])
        top = float(pk.max()) or 1.0
        # how long each sound rings: until its loudness falls to a quarter of its peak (a short "ts" vs a long "tsss"),
        # stopping at the next sound
        hop = int(0.005 * sr)
        env = np.sqrt(np.convolve(y ** 2, np.ones(hop) / hop, mode="same"))
        out = []
        for k, (t, p) in enumerate(zip(on, pk)):
            i0, i1 = int(t * sr), int(min(on[k + 1] if k + 1 < len(on) else t + 2.0, t + 2.0) * sr)
            seg = env[i0:i1]
            top_i = int(np.argmax(seg[: int(0.03 * sr)])) if len(seg) else 0
            below = np.nonzero(seg[top_i:] < 0.25 * (seg[top_i] if len(seg) else 0))[0]
            dur = ((top_i + below[0]) if len(below) else len(seg)) / sr
            out.append([round(float(t), 4), int(np.clip(40 + 87 * p / top, 20, 127)), round(float(dur), 3)])
        return out
    from ..analysis import melody, pitch

    tr = pitch.track(y, sr)
    notes = melody.transcribe(tr)
    if not notes:
        return []
    top = max(n.velocity for n in notes) or 1
    return [[round(n.onset, 4), round(n.duration, 4), round(float(n.pitch), 3), int(np.clip(60 + 60 * n.velocity / top, 30, 120))]
            for n in notes if n.duration >= 0.05]


def my_sounds():
    """Your calibrated beatbox sounds (kick / snare / hats), if you've recorded them (MouthMixer's own, or the kit's)."""
    from ..analysis import beatbox as BB

    for p in (config.paths()["calibration"], ROOT_REPO / "listening/kits/safety-off/record/my_sounds.json"):
        try:
            c = BB.Calibration(Path(p))
            if c.ready:
                return c
        except Exception:
            pass
    return None


ROOT_REPO = Path(__file__).resolve().parents[3]


def beatbox_notes(y: np.ndarray, sr: int) -> list[list[float]]:
    """A beatbox recording -> [t, velocity, GM drum note] (kick 36, snare 38, hat 42, open hat 46)."""
    from ..analysis import beatbox as BB

    cal = my_sounds()
    return [[round(h.onset, 4), int(h.velocity), BB.GM.get(h.name, 38)] for h in BB.transcribe(y, sr, cal)]


def adapt(pat: dict, tonic: int, mode: str, center: float | None) -> list[list[float]]:
    """A library pattern's notes for your song: into its key (patterns are stored relative to their own tonic), then
    moved by octaves so its middle sits where you hummed (or the usual register for that kind of part)."""
    ns = [list(n) for n in pat["notes"]]
    if pat["kind"] == "drums":
        return ns
    ns = [[n[0], n[1], n[2] + tonic, n[3]] for n in ns]
    want = center if center is not None else {"bass": 40, "chords": 60, "melody": 72, "riff": 64}.get(pat["kind"], 60)
    mid = float(np.median([n[2] for n in ns]))
    k = round((want - mid) / 12)
    return [[n[0], n[1], int(n[2] + 12 * k), n[3]] for n in ns]


def clean_vocal(aid: str) -> str:
    """A vocal take with the room's echo taken out (UVR De-Echo De-Reverb), saved as a new take; returns its id."""
    import shutil
    import tempfile
    import uuid

    from audio_separator.separator import Separator

    src = root() / "audio" / f"{re.sub(r'[^a-f0-9]', '', aid)}.wav"
    if not src.exists():
        raise HTTPException(404, "no such recording")
    with tempfile.TemporaryDirectory() as tmp:
        sep = Separator(model_file_dir=str(config.home() / "models" / "separator"), output_dir=tmp, output_format="WAV")
        # UVR De-Echo De-Reverb: measured on a pro vocal with a room added, it took the echo out completely (the
        # MelBand Roformer de-reverb left it untouched)
        sep.load_model(model_filename="UVR-DeEcho-DeReverb.pth")
        sep.separate(str(src))
        dry = next((f for f in Path(tmp).glob("*.wav") if re.search(r"no.?reverb", f.name, re.I)), None)
        if not dry:
            raise HTTPException(500, "the clean-up made no dry track")
        import soundfile as sf

        y, sr = sf.read(dry)
        y = y.mean(axis=1) if y.ndim > 1 else y
        new = uuid.uuid4().hex[:12]
        (root() / "audio" / f"{new}.wav").write_bytes(_wav(np.clip(y, -1, 1).astype(np.float32), int(sr)))
    return new


def midi_to_rows(data: bytes, bpm: float) -> list[dict]:
    """A MIDI file -> one row per track: drums split per drum note (one layer each), others as instrument rows."""
    import pretty_midi

    pm = pretty_midi.PrettyMIDI(io.BytesIO(data))
    spb = 60 / bpm
    rows = []
    for ins in pm.instruments:
        if not ins.notes:
            continue
        if ins.is_drum:
            for p in sorted({n.pitch for n in ins.notes}):
                rows.append({"name": DRUMS.get(p, f"Drum {p}"), "kind": "drum", "drum": p,
                             "notes": [[round(n.start / spb, 4), 0.25, p, n.velocity] for n in ins.notes if n.pitch == p]})
        else:
            rows.append({"name": ins.name or pretty_midi.program_to_instrument_name(ins.program), "kind": "pitch",
                         "notes": [[round(n.start / spb, 4), round((n.end - n.start) / spb, 4), n.pitch, n.velocity] for n in ins.notes]})
    return rows


def project_midi(p: dict, row_id: str | None = None) -> bytes:
    """The song (or one row) as MIDI: blocks expanded, a later-starting block plays over the one under it."""
    import pretty_midi

    bpm = float(p["bpm"])
    spb = 60 / bpm
    pm = pretty_midi.PrettyMIDI(initial_tempo=bpm)
    pats = {x["id"]: x for x in p.get("patterns", [])}
    for row in p.get("rows", []):
        if row_id and row["id"] != row_id:
            continue
        drum = row["kind"] == "drum"
        ins = pretty_midi.Instrument(program=0, is_drum=drum, name=row["name"])
        for b, s, e, pat in expanded(p, row, pats):
            for n in pat_notes(pat):
                t = b * 4 + n[0]
                if s * 4 <= round(t * 4) / 4 < e * 4:  # a hit a hair early still belongs to its bar
                    pitch = row.get("drum", 36) if drum else int(n[2])
                    ln = 0.2 if drum else n[1]
                    ins.notes.append(pretty_midi.Note(int(n[3]), int(pitch), t * spb, (t + ln) * spb))
        if ins.notes:
            pm.instruments.append(ins)
    b = io.BytesIO()
    pm.write(b)
    return b.getvalue()


def expanded(p, row, pats):
    """(block start bar, from bar, to bar, pattern): each bar plays the latest-starting block covering it (a fill laid
    over a groove plays instead of it there)."""
    bl = sorted((x for x in p.get("blocks", []) if x["row"] == row["id"] and x["pattern"] in pats), key=lambda x: x["bar"])
    out = []
    for i, x in enumerate(bl):
        pat = pats[x["pattern"]]
        s, e = x["bar"], x["bar"] + pat["bars"]
        later_cover = [(y["bar"], y["bar"] + pats[y["pattern"]]["bars"]) for y in bl[i + 1:] if y["bar"] < e]
        # bars of this block not covered by a later-starting block
        bars = [k for k in range(s, e) if not any(a <= k < b for a, b in later_cover)]
        for k in bars:
            out.append((x["bar"], k, k + 1, pat))
    return out


def pat_notes(pat):
    """A pattern's notes with its 'tidy' amount applied (raw timing kept in the pattern)."""
    t = float(pat.get("tidy", 0.7))
    g = float(pat.get("grid", 0.25))
    out = []
    for n in pat.get("notes", []):
        b = n[0] + t * (round(n[0] / g) * g - n[0])
        out.append([b] + list(n[1:]))
    return out


def add_routes(app: FastAPI) -> None:
    @app.get("/blocks")
    def page():
        from ..runtime import code_version

        html = (STATIC / "blocks.html").read_text(encoding="utf-8").replace('"/static/blocks.js"', f'"/static/blocks.js?v={code_version()}"')
        return HTMLResponse(html, headers={"Cache-Control": "no-cache, must-revalidate"})

    @app.get("/api/blocks/sounds")
    def sounds():
        return {"kits": [{"id": k, "name": v, "group": "Electronic" if k.startswith("edrum:") else "Kits"} for k, v in KITS.items()]
                + [{"id": k, "name": v["name"], "group": "Persona (matched to each song's drums)"} for k, v in persona_kits().items()],
                "drums": [{"note": k, "name": v} for k, v in DRUMS.items()],
                "instruments": [{"id": k, "name": v[0], "family": v[1], "low": v[2], "high": v[3]} for k, v in INSTRUMENTS.items()]}

    @app.get("/api/blocks/sample")
    def sample(sound: str, pitch: int, vel: int = 100):
        if not (sound in KITS or sound in INSTRUMENTS or sound.startswith("pkit:")):
            raise HTTPException(404, "unknown sound")
        return FileResponse(render_sample(sound, int(pitch), int(np.clip(vel, 1, 127))), media_type="audio/wav",
                            headers={"Cache-Control": "max-age=31536000"})

    @app.get("/api/blocks/refs")
    def refs():
        return {"refs": references()}

    @app.get("/api/blocks/ref/{slug}/{kind}/{name}")
    def ref(slug: str, kind: str, name: str):
        return FileResponse(ref_audio(slug, f"{kind}/{name}"), media_type="audio/ogg", headers={"Cache-Control": "max-age=86400"})

    @app.get("/api/blocks/ref/{slug}/env/{kind}/{name}")
    def ref_env(slug: str, kind: str, name: str):
        return envelope(slug, f"{kind}/{name}")

    @app.get("/api/blocks/ref/{slug}/contents")
    def ref_contents(slug: str):
        try:
            return {"contents": contents(slug)}
        except Exception:
            return {"contents": {}}

    @app.get("/api/blocks/projects")
    def projects():
        ps = sorted((root() / "projects").glob("*.json"), key=lambda p: -p.stat().st_mtime)
        return {"projects": [{"name": p.stem, "saved": p.stat().st_mtime} for p in ps]}

    @app.get("/api/blocks/projects/{name}")
    def load(name: str):
        p = root() / "projects" / f"{_safe(name)}.json"
        if not p.exists():
            raise HTTPException(404, "no such song")
        return json.loads(p.read_text(encoding="utf-8"))

    @app.post("/api/blocks/projects/{name}")
    def save(name: str, body: dict = Body(...)):
        p = root() / "projects" / f"{_safe(name)}.json"
        if p.exists():
            backup(p)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(body), encoding="utf-8")
        tmp.replace(p)
        return {"ok": True}

    @app.get("/api/blocks/backups/{name}")
    def backups(name: str):
        d = root() / "backups" / _safe(name)
        return {"backups": [{"file": p.name, "saved": p.stat().st_mtime} for p in sorted(d.glob("*.json"), reverse=True)] if d.exists() else []}

    @app.get("/api/blocks/backups/{name}/{file}")
    def backup_get(name: str, file: str):
        p = root() / "backups" / _safe(name) / re.sub(r"[^0-9-]", "", file.replace(".json", "")).__add__(".json")
        if not p.exists():
            raise HTTPException(404, "no such backup")
        return json.loads(p.read_text(encoding="utf-8"))

    @app.post("/api/blocks/transcribe")
    async def do_transcribe(request: Request, mode: str = "drum", sr: int = 44100):
        raw = await request.body()
        y = np.frombuffer(raw, dtype=np.float32).copy()
        if len(y) < sr // 4:
            return {"notes": []}
        return {"notes": transcribe(y, sr, "drum" if mode == "drum" else "pitch")}

    @app.post("/api/blocks/audio")
    async def audio_up(request: Request, sr: int = 44100):
        """A recorded vocal take (mono float32) -> a WAV kept with your songs; returns its id."""
        y = np.frombuffer(await request.body(), dtype=np.float32)
        if not len(y):
            raise HTTPException(400, "empty recording")
        import uuid

        aid = uuid.uuid4().hex[:12]
        (root() / "audio" / f"{aid}.wav").write_bytes(_wav(np.clip(y, -1, 1), int(sr)))
        return {"id": aid}

    @app.get("/api/blocks/audio/{aid}")
    def audio_get(aid: str):
        p = root() / "audio" / f"{re.sub(r'[^a-f0-9]', '', aid)}.wav"
        if not p.exists():
            raise HTTPException(404, "no such recording")
        return FileResponse(p, media_type="audio/wav", headers={"Cache-Control": "max-age=31536000"})

    @app.post("/api/blocks/find")
    def find_patterns(body: dict = Body(...)):
        from . import patterns as Pt

        ref = body.get("ref")
        rg = rb = None
        if ref:
            q = config.home() / "analysis" / re.sub(r"[^a-z0-9-]", "", ref) / "quick.json"
            if q.exists():
                j = json.loads(q.read_text())
                rb = float(j.get("bpm") or 0) or None
                rg = {k: v.get("pattern", "") for k, v in j.get("drums", {}).items()}
        return {"results": Pt.find(body.get("kind", "drums"), body.get("query") or None, song_tonic=int(body.get("tonic", 0)),
                                   song_mode=body.get("mode", "minor"), src=body.get("src", "all"), style=body.get("style", ""),
                                   ref_groove=rg, ref_bpm=rb, n=int(body.get("n", 40))),
                "ready": (Pt.root() / "info.json").exists()}

    @app.get("/api/blocks/pattern/{pid}")
    def pattern_get(pid: str, tonic: int = 0, mode: str = "minor", center: float | None = None):
        from . import patterns as Pt

        p = Pt.get(pid)
        if not p:
            raise HTTPException(404, "no such pattern")
        return {"id": pid, "kind": p["kind"], "name": p["name"], "src": p["src"], "tags": p.get("tags", []),
                "notes": adapt(p, tonic, mode, center)}

    @app.post("/api/blocks/beatbox")
    async def do_beatbox(request: Request, sr: int = 44100):
        y = np.frombuffer(await request.body(), dtype=np.float32).copy()
        return {"hits": beatbox_notes(y, sr) if len(y) > sr // 4 else []}

    @app.post("/api/blocks/clean-vocal/{aid}")
    def do_clean(aid: str):
        return {"id": clean_vocal(aid)}

    @app.post("/api/blocks/import-midi")
    async def import_midi(request: Request, bpm: float = 120.0):
        try:
            return {"rows": midi_to_rows(await request.body(), bpm)}
        except Exception as e:
            raise HTTPException(400, f"Couldn't read that MIDI file ({e}).")

    @app.post("/api/blocks/export-midi")
    def export_midi(body: dict = Body(...), row: str | None = None):
        return Response(project_midi(body, row), media_type="audio/midi")
