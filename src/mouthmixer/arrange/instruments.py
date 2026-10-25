"""Sampled and synthesised instruments (docs/INSTRUMENTS.md, docs/PERSONA_PRODUCTION.md §1).

Free libraries live in <library>/instruments/ (downloaded by the user, never in git). Each instrument key
("sfz:rhodes", "kit:muldjord", "synth:organ_jazz"...) maps to an SFZ file, a folder of samples turned into
SFZ on the fly, or a synth. When a library isn't installed the instrument falls back to its General MIDI
cousin, so songs still render (and the tests run) everywhere.

Licences (credits go in the game's credits where marked CC-BY):
- jRhodes3d (Jeff Learman): music made with it is free to use; the samples are not redistributed.
- Black And Blue Basses (Karoryfer): CC0. VCSL and VSCO-2 CE (Versilian Studios): CC0.
- MuldjordKit (DrumGizmo / FreePats): CC-BY 4.0. Salamander Grand Piano V3 (Alexander Holm): CC-BY 3.0.
- FreePats Tenor Saxophone and FSBS Clean Electric Guitar: CC0.
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np

from .. import config
from . import sampler, synths

SR = sampler.SR


def root() -> Path:
    import os

    return Path(os.environ["MOUTHMIXER_INSTRUMENTS"]) if os.environ.get("MOUTHMIXER_INSTRUMENTS") else config.home() / "instruments"


VSCO = "VSCO-2-CE"
VCSL = "VCSL"
# key: (source, GM fallback, family, low, high, gain, credit)
# source: an .sfz path, ("folder", path, file filter), ("bbb", articulation layers) or ("perc", map name)
SAMPLED: dict[str, dict] = {
    "sfz:rhodes": {"src": "jRhodes3d/jRhodes3d-st-no-xfade.sfz", "gm": "rhodes", "family": "keys", "range": (28, 103)},
    "sfz:piano": {"src": "Salamander/SalamanderGrandPiano-SFZ+FLAC-V3+20200602/SalamanderGrandPiano-V3+20200602.sfz",
                  "gm": "piano", "family": "keys", "range": (21, 108)},
    "sfz:bass_finger": {"src": ("bbb", [("darkblack_reg_p_map", 1, 40), ("darkblack_reg_mp_map", 41, 72),
                                        ("darkblack_reg_mf_map", 73, 104), ("darkblack_reg_f_map", 105, 127)]),
                        "gm": "finger_bass", "family": "bass", "range": (23, 64), "key_shift": 12},
    "sfz:bass_ghost": {"src": ("bbb", [("darkblack_ghost_p_map", 1, 70), ("darkblack_ghost_f_map", 71, 127)]),
                       "gm": "finger_bass", "family": "bass", "range": (23, 64), "key_shift": 12},
    "sfz:bass_stac": {"src": ("bbb", [("darkblack_stac_map", 1, 127)]), "gm": "finger_bass", "family": "bass",
                      "range": (23, 64), "key_shift": 12},  # mapped an octave up like the others (measured 2026-10-18:
    # without the shift every note sounded an octave low and B0-A#1 were silent)
    "sfz:guitar_clean": {"src": "FSBS-clean/EGuitarFSBS-clean SFZ+FLAC-20260807/EGuitarFSBS-clean bridge 20260807.sfz",
                         "gm": "clean_guitar", "family": "guitar", "range": (40, 86)},
    "sfz:tenor_sax": {"src": "TenorSax/TenorSaxophone-SFZ+FLAC-20200717/TenorSaxophone-20200717.sfz",
                      "gm": "tenor_sax", "family": "reed", "range": (44, 75)},
    "sfz:violins": {"src": ("folder", f"{VSCO}/Strings/Violin Section/susVib", ""), "gm": "strings",
                    "family": "strings", "range": (55, 100)},
    # a solo violin (University of Iowa MIS 2012 arco, pp/mf/ff, sliced from its scales by arrange/slicer.py;
    # "freely available... for any projects"): Color Your Night's verse line is one violin, not a section
    "sfz:violin_solo": {"src": ("folder", "IowaViolin/arco", ""), "gm": "violin", "family": "strings", "range": (55, 100)},
    # VSCO-2 CE flute (CC0; "LD" flute: sustain with vibrato, without, and an expressive swell): Color Your Night's
    # verse line, which YourMT3+ hears as flute-family and whose harmonics fall away like a flute's
    "sfz:flute": {"src": ("folder", f"{VSCO}/Woodwinds/Flute/susvib", ""), "gm": "flute", "family": "reed", "range": (60, 96)},
    "sfz:flute_nv": {"src": ("folder", f"{VSCO}/Woodwinds/Flute/susNV", ""), "gm": "flute", "family": "reed", "range": (60, 96)},
    "sfz:flute_exp": {"src": ("folder", f"{VSCO}/Woodwinds/Flute/expvib", ""), "gm": "flute", "family": "reed", "range": (60, 96)},
    # a bright, full-voiced trumpet (University of Iowa MIS 2014, B-flat trumpet, fortissimo with vibrato, one file per
    # note, trimmed and tuned by slicer.trim_note; "freely available for any projects"): Pull the Trigger's trumpet is far
    # brighter than VSCO's (its 2nd-3rd harmonics 11-14 dB over the fundamental)
    "sfz:trumpet_ff": {"src": ("folder", "IowaTrumpet/ff", ""), "gm": "trumpet", "family": "brass", "range": (52, 86)},
    "sfz:violins_spic": {"src": ("folder", f"{VSCO}/Strings/Violin Section/Spic", ""), "gm": "pizzicato",
                         "family": "strings", "range": (55, 100)},
    "sfz:violins_pizz": {"src": ("folder", f"{VSCO}/Strings/Violin Section/Pizz", ""), "gm": "pizzicato",
                         "family": "strings", "range": (55, 100)},
    "sfz:violas": {"src": ("folder", f"{VSCO}/Strings/Viola Section/susvib", ""), "gm": "strings",
                   "family": "strings", "range": (48, 88)},
    "sfz:cellos": {"src": ("folder", f"{VSCO}/Strings/Cello Section/susvib", ""), "gm": "strings",
                   "family": "strings", "range": (36, 76)},
    "sfz:cellos_spic": {"src": ("folder", f"{VSCO}/Strings/Cello Section/spic", ""), "gm": "pizzicato",
                        "family": "strings", "range": (36, 76)},
    "sfz:trumpet": {"src": ("folder", f"{VSCO}/Brass/Trumpet/sus", ""), "gm": "trumpet", "family": "brass",
                    "range": (54, 84)},
    "sfz:trumpet_harmon": {"src": ("folder", f"{VSCO}/Brass/Trumpet/harmonM-sus", ""), "gm": "muted_trumpet",
                           "family": "brass", "range": (52, 84)},
    "sfz:trumpet_stac": {"src": ("folder", f"{VSCO}/Brass/Trumpet/stac", ""), "gm": "trumpet", "family": "brass",
                         "range": (54, 84)},
    "sfz:trombone": {"src": ("folder", f"{VSCO}/Brass/Tenor Trombone/sus", ""), "gm": "trombone", "family": "brass",
                     "range": (34, 72)},
    "sfz:trombone_stac": {"src": ("folder", f"{VSCO}/Brass/Tenor Trombone/stac", ""), "gm": "trombone",
                          "family": "brass", "range": (34, 72)},
    "sfz:harp": {"src": ("folder", f"{VSCO}/Strings/Harp", ""), "gm": "harp", "family": "strings", "range": (24, 103)},
    "sfz:horn": {"src": ("folder", f"{VSCO}/Brass/F Horn/sus", ""), "gm": "french_horn", "family": "brass",
                 "range": (34, 77)},
    # Karoryfer Samples (CC0), added 2026-10-16 for the reference-song rebuild (PERSONA_PRODUCTION section 10)
    "sfz:egtr_clean": {"src": "Emilyguitar/Emilyguitar/emily_clean.sfz", "gm": "clean_guitar", "family": "guitar",
                       "range": (40, 88)},
    "sfz:egtr_drive": {"src": "Emilyguitar/Emilyguitar/emily_clean.sfz", "gm": "overdrive_guitar", "family": "guitar",
                       "range": (40, 88)},
    "sfz:hollow": {"src": "BlackAndGreen/Programs/04-green_twang.sfz", "gm": "clean_guitar", "family": "guitar",
                   "range": (40, 86)},
    # the same hollowbody with no drive in its chain: Color Your Night's guitar is clean (the drive read as "fuzzy")
    "sfz:hollow_dry": {"src": "BlackAndGreen/Programs/04-green_twang.sfz", "gm": "clean_guitar", "family": "guitar",
                       "range": (40, 86)},
    "sfz:gtr_black": {"src": "BlackAndGreen/Programs/07-black_twang.sfz", "gm": "clean_guitar", "family": "guitar",
                      "range": (40, 86)},
    "sfz:gtr_combo": {"src": "BlackAndGreen/Programs/10-combo_twang.sfz", "gm": "clean_guitar", "family": "guitar",
                      "range": (40, 86)},
    "sfz:gtr_black_stac": {"src": "BlackAndGreen/Programs/08-black_staccato.sfz", "gm": "clean_guitar", "family": "guitar",
                           "range": (40, 86)},
    "sfz:hollow_stac": {"src": "BlackAndGreen/Programs/05-green_staccato.sfz", "gm": "clean_guitar", "family": "guitar",
                        "range": (40, 86)},
    "sfz:weresax": {"src": "Weresax/Weresax/Programs/Sax.sfz", "gm": "alto_sax", "family": "reed", "range": (49, 80)},
    "sfz:swagbass": {"src": "Swagbass/Swagbass/swagbass_clean.sfz", "gm": "finger_bass", "family": "bass",
                     "range": (28, 67)},
    # Cozy-game instruments (2026-10-25, docs/COZY_MUSIC_RESEARCH.md): FreePats and VCSL, all CC0 (see INSTRUMENTS.md)
    "sfz:ukulele": {"src": "FreePats/Ukulele/Ukulele 20260811.sfz", "gm": "ukulele", "family": "guitar", "range": (58, 84)},
    "sfz:accordion": {"src": "FreePats/Accordion/PRESET Button Accordion HN tuned.sfz", "gm": "accordion", "family": "reed",
                      "range": (47, 91)},
    "sfz:clarinet": {"src": "FreePats/Clarinet/Clarinet-20190818.sfz", "gm": "clarinet", "family": "reed", "range": (50, 91)},
    "sfz:recorder": {"src": "FreePats/Recorder/Recorder-20201205.sfz", "gm": "recorder", "family": "wind", "range": (72, 98)},
    "sfz:acoustic_guitar": {"src": "FreePats/SteelGuitar/FSS-SteelStringGuitar-small-20200521.sfz", "gm": "steel_guitar",
                            "family": "guitar", "range": (40, 86)},
    "sfz:marimba": {"src": ("folder", f"{VCSL}/Idiophones/Struck Idiophones/Marimba", "_med_"), "gm": "marimba",
                    "family": "mallet", "range": (45, 96)},
    "sfz:xylophone": {"src": ("folder", f"{VCSL}/Idiophones/Struck Idiophones/Xylophone/Soft Mallets", "_ff_"),
                      "gm": "xylophone", "family": "mallet", "range": (65, 108)},
    "sfz:xylophone_hard": {"src": ("folder", f"{VCSL}/Idiophones/Struck Idiophones/Xylophone/Hard Mallets", "_ff_"),
                           "gm": "xylophone", "family": "mallet", "range": (65, 108)},
    "sfz:glockenspiel": {"src": ("folder", f"{VCSL}/Idiophones/Struck Idiophones/Glockenspiel", "glock_soft"),
                         "gm": "glockenspiel", "family": "mallet", "range": (79, 108)},
    "sfz:vibraphone": {"src": ("folder", f"{VCSL}/Idiophones/Struck Idiophones/Vibraphone/Soft Mallets", ""),
                       "gm": "vibraphone", "family": "mallet", "range": (53, 89)},
    "sfz:kalimba": {"src": ("folder", f"{VCSL}/Idiophones/Plucked Idiophones/Kalimba, Kenya", ""), "gm": "kalimba",
                    "family": "mallet", "range": (47, 84)},
    "sfz:hand_chimes": {"src": ("folder", f"{VCSL}/Idiophones/Struck Idiophones/Hand Chimes", ""), "gm": "tubular_bells",
                        "family": "mallet", "range": (57, 89)},
    "sfz:ocarina": {"src": ("folder", f"{VCSL}/Aerophones/Edge-blown Aerophones/Ocarina, Small/Sustain", ""),
                    "gm": "ocarina", "family": "wind", "range": (69, 93)},
    "sfz:soprano_recorder": {"src": ("folder", f"{VCSL}/Aerophones/Edge-blown Aerophones/Baroque Soprano Recorder/Sustain", ""),
                             "gm": "recorder", "family": "wind", "range": (72, 98)},
    "sfz:harmonica": {"src": ("folder", f"{VCSL}/Aerophones/Free Aerophones/Harmonica-Hohner-Special20-C/Sustains/Normal", ""),
                      "gm": "harmonica", "family": "reed", "range": (60, 96)},
    "sfz:folk_harp": {"src": ("folder", f"{VCSL}/Chordophones/Composite Chordophones/Folk Harp", ""), "gm": "harp",
                      "family": "strings", "range": (34, 92)},
    # VSCO-2 CE woodwinds and tuba (CC0) and Sonatina Symphonic Orchestra (CC Sampling Plus 1.0), 2026-10-25
    "sfz:tuba": {"src": ("folder", f"{VSCO}/Brass/Tuba/sus", ""), "gm": "tuba", "family": "brass", "range": (28, 58)},
    "sfz:tuba_stac": {"src": ("folder", f"{VSCO}/Brass/Tuba/stac", ""), "gm": "tuba", "family": "brass", "range": (28, 58)},
    "sfz:bassoon": {"src": ("folder", f"{VSCO}/Woodwinds/Bassoon/sus", ""), "gm": "bassoon", "family": "reed", "range": (34, 72)},
    "sfz:bassoon_stac": {"src": ("folder", f"{VSCO}/Woodwinds/Bassoon/stac", ""), "gm": "bassoon", "family": "reed",
                         "range": (34, 72)},
    "sfz:oboe": {"src": ("folder", f"{VSCO}/Woodwinds/Oboe/Vib", ""), "gm": "oboe", "family": "reed", "range": (58, 91)},
    "sfz:clarinet_stac": {"src": ("folder", f"{VSCO}/Woodwinds/Clarinet/stac", ""), "gm": "clarinet", "family": "reed",
                          "range": (50, 91)},
    "sfz:celesta_real": {"src": "SSO/Sonatina Symphonic Orchestra/Percussion/Celeste.sfz", "gm": "celesta", "family": "mallet",
                         "range": (60, 108)},
    "sfz:strings_pizz": {"src": "SSO/Sonatina Symphonic Orchestra/Strings - Performance/All Strings Pizzicato.sfz",
                         "gm": "pizzicato", "family": "strings", "range": (28, 96)},
    "sfz:basses_pizz": {"src": "SSO/Sonatina Symphonic Orchestra/Strings - Performance/Basses Pizzicato.sfz",
                        "gm": "pizzicato", "family": "bass", "range": (28, 60)},
    "sfz:celli_pizz": {"src": "SSO/Sonatina Symphonic Orchestra/Strings - Performance/Celli Pizzicato.sfz",
                       "gm": "pizzicato", "family": "strings", "range": (36, 76)},
}
# Variants: (base instrument, character, detune in cents per note)
VARIANTS = {"sfz:rhodes_tape": ("sfz:rhodes", "tape", 0), "sfz:piano_radio": ("sfz:piano", "radio", 0),
            "sfz:piano_old": ("sfz:piano", "old", 22), "sfz:piano_prepared": ("sfz:piano", "prepared", 0),
            # a compressed finger bass: every note holds its level like the references' (their notes stay within
            # 12 dB of the attack for 0.23-0.31 beats; ours died in 0.04-0.09)
            "sfz:bass_tight": ("sfz:bass_finger", "squash", 0)}
for _k, (_b, _c, _d) in VARIANTS.items():
    SAMPLED[_k] = dict(SAMPLED[_b], variant=(_b, _c, _d))

SYNTH_KEYS = {f"synth:organ_{k}": ("organ", k) for k in synths.ORGANS} | \
    {f"synth:{k}": ("synth", k) for k in synths.SYNTHS} | {f"synth:chip_{k}": ("chip", k) for k in synths.CHIPS} |     {f"synth:epiano_{k}": ("epiano", k) for k in synths.EPIANOS}
# Drum kits on General MIDI drum notes.
KITS = {
    "kit:muldjord": {"src": "MuldjordKit/MuldjordKit SFZ+FLAC-20201018/MuldjordKit 20201018.sfz", "gm": "kit:room",
                     # GM note -> the kit's key (kick L/R alternate, toms high to low, pedal hat = closed, soft)
                     "map": {35: 49, 36: 48, 37: 65, 38: 50, 40: 51, 42: 52, 44: 52, 46: 53, 51: 54, 59: 56, 53: 55,
                             49: 58, 57: 59, 52: 60, 55: 59, 50: 61, 48: 62, 47: 63, 45: 63, 43: 64, 41: 64},
                     "choke": {"closed": [52], "open": [53]}},
    "kit:latin": {"src": ("perc", "latin"), "gm": "kit:standard", "map": None, "choke": {}},
    # Unruly Drums (Karoryfer, CC0): a punchy live kit. Its hi-hat opens with CC4, so the open hat (46) is the same
    # program loaded with CC4 up; Frankensnare snares swap in per kit below.
    "kit:unruly": {"src": "UnrulyDrums/Programs/01-kit-sticks.sfz", "gm": "kit:room",
                   "map": {35: 36, 36: 36, 37: 69, 38: 38, 40: 40, 42: 42, 44: 44, 46: 46, 51: 51, 53: 53, 49: 49,
                           57: 57, 52: 50, 55: 55, 50: 47, 48: 45, 47: 45, 45: 43, 43: 41, 41: 41, 59: 52},
                   "choke": {},
                   "parts": {46: {"cc": {4: 127}, "key": 46, "choked_by": (42, 44)}}},
}
# Snare swaps and drum-bus characters built on the kits above: (base kit, {GM note: part}, bus fx)
KIT_VARIANTS = {
    # P3-style sampled hip-hop break: a tight steel snare, everything squashed and a little lo-fi
    "kit:break": ("kit:unruly", {38: {"src": "Frankensnare/Programs/04-12x5steel.sfz", "key": 38, "max_len": 0.28},
                                 40: {"src": "Frankensnare/Programs/04-12x5steel.sfz", "key": 40, "max_len": 0.28}}, "break"),
    # a fat maple snare for the live P3R band (BFD3 custom kit in the sound sheet)
    "kit:band": ("kit:unruly", {38: {"src": "Frankensnare/Programs/06-14x5maple.sfz", "key": 38, "max_len": 0.5}}, "band"),
    # a dry, tight disco kit (School Days' four on the floor)
    "kit:disco": ("kit:unruly", {38: {"src": "Frankensnare/Programs/11-14x8birch.sfz", "key": 38, "max_len": 0.3}}, "disco"),
    # cozy-game kit: the soft room kit plus VCSL hand percussion (claps, woodblock, claves, shakers, sleigh bells)
    "kit:cozy": ("kit:muldjord", {n: {"src": ("perc", "cozy"), "key": n} for n in (39, 54, 56, 69, 70, 75, 76, 77, 81, 82, 83)},
                 None),
}
def kit_from_choice(path: Path) -> dict:
    """Parts for a kit chosen and toned piece by piece against a reference (kick 36, snare 38, closed hat 42)."""
    import json

    ch = json.loads(Path(path).read_text())
    out = {}
    for piece, gm in (("kick", 36), ("snare", 38), ("hh", 42)):
        if piece in ch:
            c = ch[piece]
            out[gm] = {"src": c["src"], "key": c["key"], "cc": {int(k): v for k, v in (c["cc"] or {}).items()} or None,
                       "curve": c["curve"], **({"env": c["env"]} if c.get("env") else {}),
                       **({"fixed_vel": c["fixed_vel"], "vel_db": c.get("vel_db", 0.5)} if c.get("fixed_vel") else {}),
                       **({"cut_at_len": True} if piece == "hh" else {})}
    if "hh" in ch:  # the open hat from the same kit as the closed one, its length as played, cut by the closed one
        c = ch["hh"]
        mul = "Muldjord" in c["src"]  # MuldjordKit has its own open-hat key; Unruly's hat opens with CC4
        out[46] = {"src": c["src"], "key": 53 if mul else 46, "cc": None if mul else {4: 127}, "curve": c["curve"],
                   "cut_at_len": True, "choked_by": (42, 44),
                   **({"fixed_vel": c["fixed_vel"], "vel_db": c.get("vel_db", 0.5)} if c.get("fixed_vel") else {})}
    return out


for _k, (_base, _parts, _fx) in KIT_VARIANTS.items():
    KITS[_k] = dict(KITS[_base], parts={**KITS[_base].get("parts", {}), **_parts}, bus=_fx)
# Kits matched piece by piece to a reference (assets/tone/<name>_drums.json): "kit:cyn" = Color Your Night's
for _f in (Path(__file__).resolve().parents[3] / "assets" / "tone").glob("*_drums.json"):
    KITS["kit:" + _f.stem[:-6]] = dict(KITS["kit:unruly"], parts={**KITS["kit:unruly"]["parts"], **kit_from_choice(_f)},
                                        bus=None)
# GM percussion notes for the hand percussion kit (VCSL, CC0).
PERC = {
    60: ("Membranophones/Struck Membranophones/Bongos", "BongoH_Hit1"),
    61: ("Membranophones/Struck Membranophones/Bongos", "BongoL_Hit1"),
    62: ("Membranophones/Struck Membranophones/Conga", "Conga_HitFM"),  # mute (slap) high conga
    63: ("Membranophones/Struck Membranophones/Conga", "Conga_HitN"),  # open high conga
    64: ("Membranophones/Struck Membranophones/Conga", "Tumba_HitN"),  # low conga
    65: ("Membranophones/Struck Membranophones/Conga", "Quinto_HitN"),
    54: ("Idiophones/Struck Idiophones/Tambourine 1", "Tamb1_Hit"),
    80: ("Idiophones/Struck Idiophones/Triangles", "Triangle1_HitM"),  # mute triangle
    81: ("Idiophones/Struck Idiophones/Triangles", "Triangle1_Hit_"),  # open triangle
    82: ("Idiophones/Struck Idiophones/Shaker, Small", "Mid_ShakerHighFaster"),
}
# the cozy-game hand percussion (kit:cozy) on GM notes
COZY_PERC = {
    39: ("Idiophones/Struck Idiophones/Claps", "Clap_rr"),
    54: PERC[54], 81: PERC[81], 82: PERC[82],
    56: ("Idiophones/Struck Idiophones/Cowbells", "Cowbell1_Hit"),
    69: ("Idiophones/Struck Idiophones/Shaker, Large", "LShaker_Shake1D"),  # cabasa slot: a shake
    70: ("Idiophones/Struck Idiophones/Shaker, Large", "LShaker_Hit"),  # maracas slot: a short shaker hit
    75: ("Idiophones/Struck Idiophones/Claves", "Claves1_Hit"),
    76: ("Idiophones/Struck Idiophones/Woodblock", "wood_click3"),  # hi wood block
    77: ("Idiophones/Struck Idiophones/Slit Drum", "LogDrumHi_MedM"),  # low wood block: the log drum
    83: ("Idiophones/Struck Idiophones/Sleigh Bells", "Sleighbells_Hit"),
}
PERC_MAPS = {"latin": PERC, "cozy": COZY_PERC}

_NOTE_RE = re.compile(r"_([A-G]#?)(-?\d)(?:_v(\d+))?(?:_(?:rr|RR)?(\d+))?(?=[_.])", re.I)


def folder_sfz(folder: Path, name_filter: str = "") -> str:
    """SFZ text for a folder of samples named like Name_Artic_A#3_v2_rr1.wav: each recorded note covers the
    keys halfway to its neighbours, velocity layers split evenly, round robins in sequence."""
    files: dict[tuple[int, int], list[str]] = {}
    for p in sorted(folder.glob("*.wav")) + sorted(folder.glob("*.flac")):
        if name_filter and name_filter not in p.name:
            continue
        m = _NOTE_RE.search(p.name)
        if not m:
            continue
        # VSCO and VCSL name middle C "C3" (the Yamaha convention; VCSL measured 2026-10-25); note_number reads
        # C4 = 60. Without this every VSCO
        # instrument played an octave high (found 2026-10-16 when the user heard the strings "WAYYY too high").
        yamaha = ("VSCO" in str(folder) and "Harp" not in str(folder)) or "VCSL" in str(folder)
        key = sampler.note_number(m[1].lower() + m[2]) + (12 if yamaha else 0)
        files.setdefault((key, int(m[3] or 1)), []).append(p.name)
    if not files:
        return ""
    keys = sorted({k for k, _ in files})
    layers = sorted({v for _, v in files})
    out = []
    for i, k in enumerate(keys):
        lo = 0 if i == 0 else (keys[i - 1] + k) // 2 + 1
        hi = 127 if i == len(keys) - 1 else (k + keys[i + 1]) // 2
        have = [v for v in layers if (k, v) in files]
        for j, v in enumerate(have):
            lovel = 1 + round(126 * j / len(have))
            hivel = round(127 * (j + 1) / len(have))
            names = files[(k, v)]
            for r, nm in enumerate(names):
                seq = f" seq_length={len(names)} seq_position={r + 1}" if len(names) > 1 else ""
                out.append(f"<region> sample={nm} lokey={lo} hikey={hi} pitch_keycenter={k} lovel={lovel} "
                           f"hivel={hivel} amp_veltrack=60 ampeg_release=0.35{seq}")
    return "\n".join(out) + "\n"


def perc_sfz(base: Path, mapping: dict = PERC) -> str:
    """The hand percussion kit (bongos, congas, tambourine, triangles, shaker) on GM percussion notes."""
    out = []
    for key, (folder, prefix) in mapping.items():
        d = base / folder
        names = sorted(p.name for p in d.glob(f"{prefix}*.wav"))
        by_v: dict[int, list[str]] = {}
        for nm in names:
            m = re.search(r"_v(\d+)", nm)
            by_v.setdefault(int(m[1]) if m else 1, []).append(nm)
        vs = sorted(by_v)
        for j, v in enumerate(vs):
            lovel, hivel = 1 + round(126 * j / len(vs)), round(127 * (j + 1) / len(vs))
            for r, nm in enumerate(by_v[v]):
                rel = (Path(folder) / nm).as_posix()
                seq = f" seq_length={len(by_v[v])} seq_position={r + 1}" if len(by_v[v]) > 1 else ""
                out.append(f"<region> sample={rel} key={key} lovel={lovel} hivel={hivel} amp_veltrack=70 "
                           f"loop_mode=one_shot{seq}")
    return "\n".join(out) + "\n"


def _materialise(src, home: Path) -> Path | None:
    """The SFZ file for a source, writing generated wrappers into the libraries' folders (once)."""
    if isinstance(src, str):
        p = home / src
        return p if p.exists() else None
    kind = src[0]
    if kind == "folder":
        folder = home / src[1]
        if not folder.exists():
            return None
        out = folder / f"_mm_{src[2] or 'all'}.sfz"
        if not out.exists():
            text = folder_sfz(folder, src[2])
            if not text:
                return None
            out.write_text(text)
        return out
    if kind == "bbb":
        programs = home / "BlackAndBlue" / "Programs"
        if not programs.exists():
            return None
        name = "_mm_" + "_".join(m for m, _, _ in src[1]) + ".sfz"
        out = programs / name
        if not out.exists():
            text = "".join(f"<group> seq_length=4 lovel={lo} hivel={hi} amp_veltrack=45 ampeg_release=0.08\n"
                           f'#include "maps/{m}.sfz"\n' for m, lo, hi in src[1])
            out.write_text(text)
        return out
    if kind == "perc":
        base = home / VCSL
        if not base.exists():
            return None
        name = src[1] if src[1] in PERC_MAPS else "latin"
        out = base / f"_mm_{name}.sfz"
        if not out.exists():
            out.write_text(perc_sfz(base, PERC_MAPS[name]))
        return out
    return None


_CACHE: dict[str, sampler.Instrument | None] = {}


TUNING = Path(__file__).resolve().parents[3] / "assets" / "tuning"


def measure_tuning(key: str, max_regions: int = 400) -> dict[str, float]:
    """Each sample's pitch error in cents, measured (pYIN over its middle) against the note it is mapped to. Sampled
    instruments are recorded by people and drift: Black And Green's low strings sat 10-20 cents sharp, enough to
    put a strummed chord out of tune with itself. Saved to assets/tuning/<key>.json; `instrument()` applies it."""
    import json

    import librosa

    inst = instrument(key)
    out: dict[str, float] = {}
    for r in inst.regions[:max_regions]:
        name = str(r.sample)
        if name in out:
            continue
        x = sampler.load_sample(r.sample).mean(axis=0)
        n = len(x)
        if n < int(0.3 * SR):
            continue
        mid = x[int(0.05 * SR):min(n, int(0.8 * SR))]
        want = r.center + r.transpose + r.tune / 100
        if want < 28:  # too low to read reliably
            continue
        f0, vo, _ = librosa.pyin(mid, fmin=librosa.midi_to_hz(want - 7), fmax=librosa.midi_to_hz(want + 7), sr=SR,
                                 hop_length=512, resolution=0.05,  # pYIN needs a range wide enough for its states
                                 frame_length=8192 if want < 48 else 2048)
        if vo is None or vo.sum() < 5:
            continue
        cents = float(np.nanmedian(librosa.hz_to_midi(f0[vo])) - (r.center + r.transpose)) * 100 - r.tune
        if abs(cents) < 80:  # beyond that it is a mapping question, not drift
            out[name] = round(cents, 1)
    TUNING.mkdir(parents=True, exist_ok=True)
    (TUNING / f"{key.replace(':', '_')}.json").write_text(json.dumps(out, indent=0))
    _CACHE.pop(key, None)
    return out


def apply_tuning(key: str, inst) -> None:
    """Pull each sample onto its note with the measured correction (assets/tuning/<key>.json), when there is one."""
    import json

    f = TUNING / f"{key.replace(':', '_')}.json"
    if not f.exists():
        return
    fix = json.loads(f.read_text())
    for r in inst.regions:
        c = fix.get(str(r.sample))
        if c is not None:
            r.tune -= c


def instrument(key: str) -> sampler.Instrument | None:
    """The loaded instrument, or None when its library isn't installed."""
    if key not in _CACHE:
        spec = SAMPLED.get(key) or KITS.get(key)
        if spec and spec.get("variant"):
            _CACHE[key] = instrument(spec["variant"][0])
            return _CACHE[key]
        path = _materialise(spec["src"], root()) if spec else None
        try:
            inst = sampler.Instrument(path) if path else None
        except (ValueError, OSError):
            inst = None
        if inst is not None and key not in KITS:
            apply_tuning(key, inst)
        if inst is not None and key in KITS and KITS[key]["choke"]:
            closed, opened = KITS[key]["choke"]["closed"], KITS[key]["choke"]["open"]
            for r in inst.regions:
                if r.lokey in closed:
                    r.group = 1
                elif r.lokey in opened:
                    r.group, r.off_by = 2, 1
        _CACHE[key] = inst
    return _CACHE[key]


# Transition effects (docs/PERSONA_PRODUCTION.md rule 14): a reverse cymbal swelling into the note's end and a
# sub boom on its start. Notes: (start, length, key, velocity); the swell ends where the note ends.
SFX = {"sfx:reverse_crash", "sfx:boom", "sfx:scratch", "kit:chip"}


def sfx(key: str, notes_sec, total_sec: float, rng) -> np.ndarray:
    n = int(total_sec * SR)
    out = np.zeros((2, n), dtype=np.float32)
    if key == "sfx:reverse_crash":
        kit = instrument("kit:muldjord")
        if kit is not None:
            r = max((r for r in kit.regions if r.lokey == 58), key=lambda r: r.hivel)
            crash = sampler.load_sample(r.sample)
        else:  # no kit installed: shaped noise
            t = np.arange(int(2.5 * SR)) / SR
            crash = np.stack([rng.normal(0, 0.3, len(t)) * np.exp(-t * 1.6)] * 2).astype(np.float32)
        for s, l, _, v in notes_sec:
            m = min(int(l * SR), crash.shape[1])
            seg = crash[:, :m][:, ::-1] * (v / 127)
            end = int((s + l) * SR)
            a = max(0, end - m)
            out[:, a:end] += seg[:, m - (end - a):]
    elif key == "kit:chip":
        return synths.chip_drums(notes_sec, total_sec, rng)
    elif key == "sfx:scratch":
        # a record scratch (Persona 3's DJ colour): a brass stab dragged forward and back on a turntable curve.
        # The note's key picks the move: 60 a baby scratch (forward-back), 62 a chirp (forward, cut), 64 a scribble.
        src = instrument("sfz:trumpet_stac")
        if src is not None:
            r = max((r for r in src.regions if r.center >= 60), key=lambda r: (r.hivel, -abs(r.center - 64)))
            smp = sampler.load_sample(r.sample).mean(axis=0)[: int(0.5 * SR)]
        else:
            smp = rng.normal(0, 0.3, int(0.5 * SR)) * np.exp(-np.arange(int(0.5 * SR)) / SR * 6)
        for s, l, k, v in notes_sec:
            m = int(min(l, 0.6) * SR)
            t = np.linspace(0, 1, m)
            if k == 62:
                pos = 0.25 * np.sin(np.pi * t / 2) ** 2
                gate = (t < 0.7).astype(float)
            elif k == 64:
                pos = 0.18 * (t + 0.04 * np.sin(2 * np.pi * 12 * t))
                gate = (np.sin(2 * np.pi * 14 * t) > -0.3).astype(float)
            else:
                pos = 0.22 * np.sin(np.pi * t)
                gate = np.ones(m)
            idx = np.clip(pos * len(smp), 0, len(smp) - 2)
            seg = np.interp(idx, np.arange(len(smp)), smp) * gate * (v / 127)
            seg *= np.minimum(1, np.abs(np.gradient(pos)) * SR / 4 + 0.05)  # quieter where the record slows down
            a = int(s * SR)
            e = min(n, a + m)
            out[:, a:e] += seg[: e - a][None, :] * 1.6
    elif key == "sfx:boom":
        for s, l, _, v in notes_sec:
            m = min(int(max(l, 1.2) * SR), n - int(s * SR))
            t = np.arange(m) / SR
            f = 38 + 50 * np.exp(-t * 9)
            x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 2.4) * (v / 127)
            x[: int(0.004 * SR)] += rng.normal(0, 0.2, int(0.004 * SR))
            a = int(s * SR)
            out[:, a:a + m] += x[None, :] * 0.8
    return out


MODES = ("gtr:", "gtrm:", "legato:")  # playing modes on top of an instrument (see render)


def _base(key: str) -> str:
    for m in MODES:
        if key.startswith(m):
            return key[len(m):]
    return key


def play_guitar(key: str, notes_sec, total_sec: float, rng, damp: float = 0.03, letgo: float = 0.12,
                wide: bool = True) -> np.ndarray:
    """A strummed electric, played like one (arrange/guitar.py, Color Your Night's guitar measured): notes starting
    together are one strum, its strings swept low to high ~6 ms apart; each strum gets the pick's click; the next
    strum damps the last in `damp` s (ringing over it hid the new attack), a chord let go fades in `letgo` s (a sample's
    own release stopped dead); the part is widened (`wide`; Color Your Night's intro guitar is wide, its verse guitar
    nearly mono, and a widener on a mono part sounds phasey)."""
    from . import guitar as GT

    n_total = int(total_sec * SR)
    out = np.zeros((2, n_total), np.float32)
    groups: list[list] = []
    for nt in sorted(notes_sec, key=lambda x: x[0]):
        if groups and nt[0] - groups[-1][0][0] <= 0.03:
            groups[-1].append(nt)
        else:
            groups.append([nt])
    starts = [g[0][0] for g in groups]
    for i, g in enumerate(groups):
        t0 = g[0][0]
        nxt = starts[i + 1] if i + 1 < len(starts) else t0 + 4.0
        held = max(l for _, l, _, _ in g)
        dur = min(held, nxt - t0)
        cut = nxt - t0 <= held
        fade = damp if cut else letgo
        length = min(dur + fade, (n_total - int(t0 * SR)) / SR)
        if length <= 0.03:
            continue
        sweep = len({p for _, _, p, _ in g}) > 1 and max(s for s, _, _, _ in g) - t0 < 1e-3
        ns = [((k * 0.006 if sweep else s - t0), dur + 0.4, p, v)
              for k, (s, l, p, v) in enumerate(sorted(g, key=lambda x: x[2]))]
        buf = render(key, ns, length, rng)
        buf = GT.shape(buf, fade=None, max_boost_db=0.0, pick_db=6.0)
        f0 = int(dur * SR)
        if f0 < buf.shape[1]:
            buf[:, f0:] *= (np.cos(np.linspace(0, np.pi / 2, buf.shape[1] - f0)) ** 2)[None, :]
        a = int(t0 * SR)
        m = min(buf.shape[1], n_total - a)
        out[:, a:a + m] += buf[:, :m]
    return GT.widen(out) if wide else np.stack([out.mean(axis=0)] * 2).astype(np.float32)


def available(key: str) -> bool:
    key = _base(key).split("@", 1)[0]
    if key in SYNTH_KEYS or key in SFX:
        return True
    return instrument(key) is not None


def handles(key: str) -> bool:
    key = _base(key).split("@", 1)[0]
    return key in SAMPLED or key in KITS or key in SYNTH_KEYS or key in SFX


def fallback(key: str) -> str:
    key = _base(key).split("@", 1)[0]
    if key in SYNTH_KEYS or key in SFX:
        return key
    return (SAMPLED.get(key) or KITS.get(key))["gm"]


def render(key: str, notes_sec: list[tuple[float, float, int, int]], total_sec: float, rng) -> np.ndarray:
    """notes_sec: (start s, length s, key, velocity). Returns (2, n) float32 with the instrument's own effects.
    `base@name`: the base instrument through the tone curve fitted to a reference (arrange/tone.py).
    `gtr:<key>` / `gtrm:<key>`: strummed like a guitar (`play_guitar`), widened / mono. `legato:<key>`: notes that touch (gap <= 20 ms) are slurred,
    the rest tongued / bowed afresh (arrange/legato.py)."""
    if key.startswith("gtr:"):
        return play_guitar(key[4:], notes_sec, total_sec, rng)
    if key.startswith("gtrm:"):
        return play_guitar(key[5:], notes_sec, total_sec, rng, wide=False)
    if key.startswith("legato:"):
        from . import legato

        base = key[7:]
        return legato.render(lambda l, p, v: render(base, [(0.0, l, p, v)], l + 0.4, rng), list(notes_sec), total_sec,
                             join_gap=0.02, skip=0.06)
    if "@" in key:
        from . import tone

        base, name = key.split("@", 1)
        x = render(base, notes_sec, total_sec, rng)
        g = tone.curve(name, base)
        return tone.apply(x, g) if g else x
    if key in SFX:
        return sfx(key, notes_sec, total_sec, rng)
    if key in SYNTH_KEYS:
        kind, preset = SYNTH_KEYS[key]
        if kind == "organ":
            return synths.organ(notes_sec, total_sec, preset, rng)
        if kind == "epiano":
            return synths.epiano(notes_sec, total_sec, preset, rng)
        if kind == "chip":
            return synths.chip(notes_sec, total_sec, preset, rng)
        return synths.synth(notes_sec, total_sec, preset, rng)
    inst = instrument(key)
    if key in KITS:
        return render_kit(key, inst, notes_sec, total_sec, rng)
    shift = SAMPLED[key].get("key_shift", 0)  # libraries mapped as written, an octave above how they sound
    var = SAMPLED[key].get("variant")
    if var:
        base, character, detune = var
        if character == "prepared":  # muted strings: every note short, a little louder
            notes_sec = [(s, min(l, 0.18), p, min(127, v + 10)) for s, l, p, v in notes_sec]
        x = inst.render([(s, l, p + shift + (rng.normal(0, detune / 100) if detune else 0), v) for s, l, p, v in notes_sec],
                        total_sec, rng)
        return variant_fx(character, post_fx(base, x, rng), rng)
    x = inst.render([(s, l, p + shift, v) for s, l, p, v in notes_sec], total_sec, rng)
    return post_fx(key, x, rng)


_PART_CACHE: dict = {}


def _part_instrument(src: str | None, base_src, cc: dict | None):
    k = (src or str(base_src), tuple(sorted((cc or {}).items())))
    if k not in _PART_CACHE:
        p = _materialise(src or base_src, root()) if not isinstance(src, str) else root() / src
        try:
            _PART_CACHE[k] = sampler.Instrument(p, cc=cc) if p and p.exists() else None
        except (ValueError, OSError):
            _PART_CACHE[k] = None
    return _PART_CACHE[k]


def render_kit(key: str, inst, notes_sec, total_sec: float, rng) -> np.ndarray:
    """A kit: GM notes through the kit's map; notes with a part of their own (another library's snare, the open
    hat with its CC up) render through that part, an open hat cut short by the next closed or pedal hat, through
    the part's tone curve if it has one (fitted to a reference's drum, arrange/tone.py); then the kit's bus.
    `parts` may also hold every piece (a kit built piece by piece from analysed references)."""
    spec = KITS[key]
    mp, parts = spec["map"], spec.get("parts", {})
    main = [(s, l, mp.get(int(p), int(p)) if mp else int(p), v) for s, l, p, v in notes_sec if int(p) not in parts]
    out = sampler.render_kit(inst, main, total_sec, rng) if main else np.zeros((2, int(total_sec * SR)), np.float32)
    for gm, part in parts.items():
        mine = [(s, l, part.get("key", gm), v) for s, l, p, v in notes_sec if int(p) == gm]
        pi = _part_instrument(part.get("src"), spec["src"], part.get("cc"))
        if not mine or pi is None:
            continue
        stops = sorted(s for s, _, p, _ in notes_sec if int(p) in part.get("choked_by", ()))
        buf = np.zeros_like(out) if part.get("curve") else out  # a part with a tone curve renders on its own
        for s, l, k, v in mine:
            if s >= total_sec - 0.01:
                continue
            if part.get("fixed_vel"):  # one sound per drum: the same sample layer every hit, its velocity a level
                # (vel_db dB per step under 127), so a soft ghost snare is the backbeat snare played quieter
                x = sampler.render_kit(pi, [(0.0, l, k, part["fixed_vel"])], min(total_sec - s, 4.0), rng)
                x = x * np.float32(10 ** ((min(127, v) - 127) * part.get("vel_db", 0.5) / 20))
            else:
                x = sampler.render_kit(pi, [(0.0, l, k, v)], min(total_sec - s, 4.0), rng)
            if part.get("env"):  # the hit's level over its first moments, shaped to a reference's (gain per 2 ms)
                env = np.asarray(part["env"], dtype=np.float32)
                g = np.interp(np.arange(x.shape[1]), np.arange(len(env)) * 0.002 * SR, env, right=float(env[-1]))
                x = x * g[None, :].astype(np.float32)
            if part.get("cut_at_len"):  # each hit rings as long as its note says (a hat's measured length)
                c = int(max(0.02, l) * SR)
                if c < x.shape[1]:
                    f = min(int(0.012 * SR), x.shape[1] - c)
                    x[:, c:c + f] *= np.linspace(1, 0, f)
                    x[:, c + f:] = 0
            if part.get("max_len"):  # a swapped snare's ring stops where a drummer's would
                c = int(part["max_len"] * SR)
                if c < x.shape[1]:
                    f = min(int(0.08 * SR), x.shape[1] - c)
                    x[:, c:c + f] *= np.linspace(1, 0, f)
                    x[:, c + f:] = 0
            nxt = next((t for t in stops if t > s + 0.01), None)
            if nxt is not None and int((nxt - s) * SR) < x.shape[1]:
                cut = int((nxt - s) * SR)
                f = min(int(0.01 * SR), x.shape[1] - cut)
                x[:, cut:cut + f] *= np.linspace(1, 0, f)
                x[:, cut + f:] = 0
            a = int(s * SR)
            m = min(x.shape[1], buf.shape[1] - a)
            if m > 0:
                buf[:, a:a + m] += x[:, :m]
        if part.get("curve"):
            from . import tone

            out += tone.apply(buf, part["curve"])[:, : out.shape[1]]
    return kit_bus(spec.get("bus"), out)


def kit_bus(kind: str | None, x: np.ndarray) -> np.ndarray:
    """Drum-bus characters: 'break' a sampled hip-hop break (hard compression, saturation, 26 kHz resample,
    dulled top: the Dance Mega Drums / S3000 sound of P3), 'band' a glued live kit, 'disco' dry and tight."""
    from pedalboard import (Compressor, Distortion, Gain, HighShelfFilter, LowpassFilter, LowShelfFilter, Pedalboard,
                            PeakFilter, Resample)

    if not kind:
        return x
    if kind == "break":
        fx = [Compressor(threshold_db=-16, ratio=4, attack_ms=6, release_ms=60), Distortion(drive_db=5), Gain(-4),
              Resample(target_sample_rate=26040), LowpassFilter(11000), PeakFilter(cutoff_frequency_hz=180, gain_db=3, q=0.8),
              PeakFilter(cutoff_frequency_hz=2200, gain_db=2, q=1.0)]
    elif kind == "band":
        fx = [Compressor(threshold_db=-18, ratio=3, attack_ms=10, release_ms=90), LowShelfFilter(cutoff_frequency_hz=90, gain_db=2),
              HighShelfFilter(cutoff_frequency_hz=8000, gain_db=2)]
    else:
        fx = [Compressor(threshold_db=-16, ratio=4, attack_ms=2, release_ms=50), PeakFilter(cutoff_frequency_hz=400, gain_db=-3, q=1.0),
              HighShelfFilter(cutoff_frequency_hz=9000, gain_db=3)]
    return Pedalboard(fx)(x.astype(np.float32), SR)


def variant_fx(character: str, x: np.ndarray, rng) -> np.ndarray:
    """Worn tape (wow and flutter, dull top, saturation), a radio through the wall (300-3 kHz, drive), an old
    upright (detuned per note above, plus a honky mid), a prepared piano (a metallic ring on top)."""
    from pedalboard import Distortion, Gain, HighpassFilter, LowpassFilter, Pedalboard, PeakFilter

    x = x.astype(np.float32)
    if character == "tape":
        t = np.arange(x.shape[1])
        d = 0.0025 * SR * (1 + np.sin(2 * np.pi * 0.55 * t / SR)) / 2 + 0.0004 * SR * (1 + np.sin(2 * np.pi * 7 * t / SR)) / 2
        pos = np.clip(t - d - 2, 0, x.shape[1] - 1)
        i0 = pos.astype(np.int64)
        fr = (pos - i0).astype(np.float32)
        x = x[:, i0] * (1 - fr) + x[:, np.minimum(i0 + 1, x.shape[1] - 1)] * fr
        return Pedalboard([LowpassFilter(5500), Distortion(drive_db=8), Gain(-6)])(x.astype(np.float32), SR)
    if character == "radio":
        mono = x.mean(axis=0, keepdims=True).repeat(2, axis=0)
        return Pedalboard([HighpassFilter(300), LowpassFilter(3000), PeakFilter(cutoff_frequency_hz=1200, gain_db=4, q=0.8),
                           Distortion(drive_db=12), Gain(-9)])(mono.astype(np.float32), SR)
    if character == "squash":
        from pedalboard import Compressor

        return Pedalboard([Compressor(threshold_db=-30, ratio=8, attack_ms=0.5, release_ms=90), Gain(12),
                           Distortion(drive_db=3), Gain(-3)])(x, SR)
    if character == "old":
        return Pedalboard([PeakFilter(cutoff_frequency_hz=1500, gain_db=4, q=1.2), LowpassFilter(7000)])(x, SR)
    if character == "prepared":
        t = np.arange(x.shape[1]) / SR
        ring = x * np.sin(2 * np.pi * 1730 * t)[None, :] * 0.35
        return Pedalboard([PeakFilter(cutoff_frequency_hz=900, gain_db=-4, q=0.7)])((x + ring).astype(np.float32), SR)
    return x


def post_fx(key: str, x: np.ndarray, rng) -> np.ndarray:
    """The instrument's own character (docs/PERSONA_PRODUCTION.md rules 1 and 7)."""
    from pedalboard import Chorus, Distortion, Gain, HighpassFilter, LowpassFilter, Pedalboard, PeakFilter

    x = x.astype(np.float32)
    if key == "sfz:rhodes":
        # Pan Cake Kore style: auto-pan, a little chorus, a touch of amp; no distortion
        t = np.arange(x.shape[1]) / SR
        pan = 0.35 * np.sin(2 * np.pi * 0.45 * t)
        mono = x.mean(axis=0)
        x = np.stack([mono * np.sqrt(0.5 - pan / 2) * 1.414, mono * np.sqrt(0.5 + pan / 2) * 1.414]) * 0.5 + x * 0.5
        x = Pedalboard([Chorus(rate_hz=0.8, depth=0.18, mix=0.3), Distortion(drive_db=4), Gain(-3.5),
                        PeakFilter(cutoff_frequency_hz=300, gain_db=-4.0, q=0.8),
                        PeakFilter(cutoff_frequency_hz=1200, gain_db=2.0, q=0.8)])(x.astype(np.float32), SR)
    elif key == "sfz:piano" or SAMPLED.get(key, {}).get("family") in ("strings", "brass"):
        # Salamander and the VSCO sections are recorded wide (the VSCO violins even have more side than middle,
        # which thins out on mono speakers); in a band mix they sit nearer the middle: 60% width
        mid, side = x.mean(axis=0), (x[0] - x[1]) / 2
        x = np.stack([mid + 0.6 * side, mid - 0.6 * side])
    elif key == "sfz:egtr_drive":
        # an overdriven amp and a 4x12 cab: drive, a mid push, the cab's roll-off above 5 kHz (the BMD/FMFL rhythm guitar)
        x = Pedalboard([HighpassFilter(90), Gain(6), Distortion(drive_db=22), LowpassFilter(5200),
                        PeakFilter(cutoff_frequency_hz=750, gain_db=3, q=0.8), PeakFilter(cutoff_frequency_hz=2800, gain_db=-2, q=1.2),
                        Gain(-14)])(x, SR)
    elif key == "sfz:hollow_dry":
        x = Pedalboard([HighpassFilter(100), PeakFilter(cutoff_frequency_hz=2600, gain_db=2, q=0.9)])(x, SR)
    elif key in ("sfz:egtr_clean", "sfz:hollow", "sfz:hollow_stac"):
        x = Pedalboard([HighpassFilter(100), Distortion(drive_db=3), Gain(-2),
                        PeakFilter(cutoff_frequency_hz=2600, gain_db=2, q=0.9)])(x, SR)
    elif key == "sfz:guitar_clean":
        x = Pedalboard([HighpassFilter(110), Distortion(drive_db=6), Gain(-5),
                        PeakFilter(cutoff_frequency_hz=2400, gain_db=3, q=0.9)])(x, SR)
    elif key.startswith("sfz:bass"):
        # neck pickup is warm; add the Fender's clank and growl around 800 Hz-2 kHz
        x = Pedalboard([PeakFilter(cutoff_frequency_hz=350, gain_db=-2.5, q=0.9),
                        PeakFilter(cutoff_frequency_hz=900, gain_db=3.0, q=0.9),
                        PeakFilter(cutoff_frequency_hz=2200, gain_db=2.0, q=1.2)])(x, SR)
    return x.astype(np.float32)


def credits() -> list[str]:
    return ["MuldjordKit by the DrumGizmo team (CC-BY 4.0)", "Salamander Grand Piano by Alexander Holm (CC-BY 3.0)",
            "jRhodes3d by Jeff Learman", "Black And Blue Basses by Karoryfer Samples (CC0)",
            "VSCO-2 Community Edition and VCSL by Versilian Studios (CC0)", "FreePats tenor sax and FSBS guitar (CC0)",
            "Emilyguitar, Black And Green Guitars, Weresax, Swagbass, Frankensnare and "
            "Unruly Drums by Karoryfer Samples (CC0)"]
