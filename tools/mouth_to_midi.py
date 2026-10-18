"""Turn a recording made over a practice track (tools/practice_tracks.py) into MIDI for the song kit.
The four "ta"s in bar 2 line the recording up with the practice track (any recorder, any delay, wired or not).

  python tools/mouth_to_midi.py safety-off <recording> 00_calibrate_drums
      learns your kick / snare / hi-hat / open hat from the calibration take -> record/my_sounds.json
  python tools/mouth_to_midi.py safety-off <recording> 01_drums_verse
      your beatbox, each of the 4 rounds as drum MIDI, the steadiest picked -> record/out/
      drums_verse_round<N>.mid, drums_verse_best.mid (an 8-bar loop from bar 1), a preview of the best round on
      the kit's drums over the practice music; once verse and chorus are both in, drums_full_song.mid (your
      verse groove in the intro, verses, keys solo and outro, your chorus groove in the choruses and the bridge)
Any audio format (phone .m4a, .mp3, .wav...): ffmpeg reads it.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import librosa
import numpy as np
import pretty_midi
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_kit import KITS, SONGS  # noqa: E402

from mouthmixer.analysis import beatbox as BB  # noqa: E402
from mouthmixer.analysis.timing import quantize  # noqa: E402

SR = 44100
ROOT = Path(__file__).resolve().parents[1]


def read_any(path):
    """Mono 44.1 kHz from any format, through ffmpeg."""
    try:
        exe = "ffmpeg"
        subprocess.run([exe, "-version"], capture_output=True, check=True)
    except Exception:
        import imageio_ffmpeg

        exe = imageio_ffmpeg.get_ffmpeg_exe()
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "x.wav"
        subprocess.run([exe, "-y", "-loglevel", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), str(out)], check=True)
        y, _ = sf.read(out)
    return y.astype(np.float32)


def find_offset(y, beat, ta_bar=2):
    """Where bar 1 of the practice track sits in the recording, from the four "ta"s on bar 2's clicks: the first four
    sounds a beat apart that come after at least a beat and a half of quiet (bar 1 is for listening). What follows
    the "ta"s doesn't matter (in the calibration the kicks carry straight on at the same spacing)."""
    on = BB.onsets(y[: int(20 * SR)], SR)
    for i in range(len(on)):
        if i and on[i] - on[i - 1] < 1.5 * beat:
            continue  # not after a quiet stretch
        run, j = [on[i]], i + 1
        while len(run) < 4 and j < len(on):
            gap = on[j] - run[-1]
            if abs(gap - beat) < 0.2 * beat:
                run.append(on[j])
            elif gap > 1.2 * beat:
                break
            j += 1
        if len(run) == 4:
            k = np.arange(4)
            offset = float(np.mean(np.array(run) - ((ta_bar - 1) * 4 + k) * beat))
            spread = float(np.std(np.array(run) - (offset + ((ta_bar - 1) * 4 + k) * beat)) * 1000)
            return offset, spread, 4
    raise SystemExit("Couldn't find the four 'ta's on bar 2's clicks in the first 20 seconds. Stay quiet for bar 1, "
                     "say 'ta' clearly on each of bar 2's four clicks, then go on; try again.")


def main(slug, rec, track):
    K = KITS[slug]
    R = ROOT / "listening/kits" / slug / "record"
    L = json.load(open(R / "layout.json"))
    T = L["tracks"][track]
    beat, bar = L["beat_s"], 4 * L["beat_s"]
    y = read_any(rec)
    off, spread, run = find_offset(y, beat, L["ta_bar"])
    off -= 0  # bar 1 of the practice track (its lead-in silence is before bar 1, so it doesn't matter here)
    print(f"lined up: bar 1 is at {off:.2f} s in your recording (your 'ta's were within {spread:.0f} ms of the clicks)")
    cal = BB.Calibration(R / "my_sounds.json")
    if T["kind"] == "calibrate":
        cal.examples = []
        for b in T["blocks"]:
            a = off + (b["from_bar"] - 1) * bar - 0.08
            seg = y[max(0, int(a * SR)):int((a + b["bars"] * bar + 0.3) * SR)]
            n = BB.calibrate_from_take(seg, SR, b["sound"], cal)
            print(f"  {b['sound']}: {n} examples{'  (expected 12: check this block)' if abs(n - 12) > 3 and n else ''}"
                  f"{'  (none: skipped?)' if not n else ''}")
        cal.save()
        print("saved your sounds:", cal.path)
        return
    if not cal.ready:
        print("  (no calibration yet: sorting hits by sound alone; record 00_calibrate_drums first for better results)")
    out = R / "out"
    out.mkdir(exist_ok=True)
    sec, nb = T["section"], T["loop_bars"]
    rounds = []
    for r in range(T["rounds"]):
        a = off + (L["count_in_bars"] + r * nb) * bar
        seg = y[max(0, int((a - 0.06) * SR)):int((a + nb * bar + 0.05) * SR)]
        hits = BB.transcribe(seg, SR, cal if cal.ready else None)
        hits = [h for h in hits if 0 <= (h.onset - 0.06) < nb * bar]
        if not hits:
            rounds.append((r, [], 9.0))
            continue
        beats = np.array([(h.onset - 0.06) / beat for h in hits])
        dev = np.abs(beats * 4 - np.round(beats * 4)) / 4 * beat * 1000  # ms off the 16th grid
        q = quantize(beats, strength=0.7, subdiv=4)
        # a hit pulled onto the loop's end belongs to the next time round (it would land past the section)
        notes = [(float(b), BB.GM.get(h.name, 38), h.velocity, h.name) for b, h in zip(q, hits) if b < nb * 4 - 0.06]
        rounds.append((r, notes, float(np.median(dev))))
        write_mid(out / f"drums_{sec}_round{r + 1}.mid", [(b, p, v) for b, p, v, _ in notes], L["bpm"])
        kinds = {k: sum(1 for *_, n in notes if n == k) for k in ("kick", "snare", "hat", "open_hat")}
        print(f"  round {r + 1}: {len(notes)} hits {kinds}, timing {np.median(dev):.0f} ms off the grid (median)")
    good = [x for x in rounds if x[1]]
    if not good:
        raise SystemExit("No hits found after the count-in. Was the recording too quiet?")
    r, notes, dev = min(good, key=lambda x: x[2] + (0 if len(x[1]) >= 4 * nb else 20))
    write_mid(out / f"drums_{sec}_best.mid", [(b, p, v) for b, p, v, _ in notes], L["bpm"])
    print(f"best: round {r + 1} -> {out / f'drums_{sec}_best.mid'}")
    preview(slug, R, track, notes, L)
    full_song(K, R, L)


def write_mid(path, notes, bpm):
    pm = pretty_midi.PrettyMIDI(initial_tempo=bpm)
    ins = pretty_midi.Instrument(program=0, is_drum=True, name="Drums (yours)")
    spb = 60 / bpm
    for b, p, v in notes:
        ins.notes.append(pretty_midi.Note(int(v), int(p), b * spb, b * spb + 0.1))
    pm.instruments.append(ins)
    pm.write(str(path))


def preview(slug, R, track, notes, L):
    """Your round played on the kit's drums over the practice music, so you hear it as drums straight away."""
    from mouthmixer.arrange import instruments as I
    from mouthmixer.arrange import styles  # noqa: F401
    from mouthmixer.arrange.render import write_audio

    beat = L["beat_s"]
    music, _ = sf.read(R / f"{track}.ogg")
    start = L["lead_s"] + L["count_in_bars"] * 4 * beat
    nb = L["tracks"][track]["loop_bars"]
    seg = music[int(start * SR):int((start + nb * 4 * beat + 1) * SR)].T
    dn = [(b * beat, 0.2, p, v) for b, p, v, _ in notes]
    d = I.render("kit:ptt", dn, seg.shape[1] / SR, np.random.default_rng(0))
    mix = seg[:, : d.shape[1]] * 0.8 + d[:, : seg.shape[1]] / (np.abs(d).max() + 1e-9) * 0.7
    write_audio(np.tile(mix, (1, 2)) / max(1.0, np.abs(mix).max() / 0.95), R / "out" / f"preview_drums_{L['tracks'][track]['section']}.ogg")


def full_song(K, R, L):
    """Both grooves in: the drums for the whole song."""
    loops = {}
    for sec in ("verse", "chorus"):
        p = R / "out" / f"drums_{sec}_best.mid"
        if p.exists():
            loops[sec] = [(n.start / (60 / L["bpm"]), n.pitch, n.velocity) for n in pretty_midi.PrettyMIDI(str(p)).instruments[0].notes]
    if len(loops) < 2:
        return
    S = json.load(open(SONGS / K["song"] / "song.json", encoding="utf-8"))
    v = S["versions"][K["version"]]
    use = {"Intro": "verse", "Verse 1": "verse", "Verse 2": "verse", "Keys solo": "verse", "Outro": "verse",
           "Chorus 1": "chorus", "Chorus 2": "chorus", "Chorus 3": "chorus", "Bridge": "chorus"}
    notes = []
    for s in v["sections"]:
        loop = loops[use.get(s["name"], "verse")]
        first = s["start"] + (2 if s["name"] == "Intro" else 0)  # the intro's first two bars stay the hook alone
        for b0 in range(first, s["start"] + s["bars"], 8):
            notes += [(b0 * 4 + b, p, vel) for b, p, vel in loop if b0 * 4 + b < (s["start"] + s["bars"]) * 4]
    write_mid(R / "out" / "drums_full_song.mid", notes, L["bpm"])
    print("both grooves in: the whole song's drums ->", R / "out" / "drums_full_song.mid")


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]), sys.argv[3])
