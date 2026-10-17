"""YourMT3 MIDI -> {program: [notes]} JSON, plus a summary of what it heard. Usage: ymt3_read.py file.mid out.json"""
import json
import sys
from collections import defaultdict

import mido

NAMES = {0: "acoustic piano", 1: "acoustic piano", 2: "electric piano", 3: "acoustic piano", 4: "electric piano",
         5: "electric piano", 6: "harpsichord", 7: "clavinet", 16: "organ", 17: "organ", 18: "organ", 24: "guitar (nylon)",
         25: "guitar (steel)", 26: "guitar (jazz)", 27: "guitar (clean)", 28: "guitar (muted)", 29: "guitar (drive)",
         30: "guitar (dist)", 32: "bass", 33: "bass", 34: "bass", 35: "bass", 40: "violin", 41: "viola", 42: "cello",
         48: "strings", 49: "strings", 56: "trumpet", 57: "trombone", 61: "brass", 65: "sax", 66: "sax", 73: "flute",
         80: "synth lead", 81: "synth lead", 88: "synth pad", 100: "voice", 101: "voice (chorus)", 128: "drums"}

mid = mido.MidiFile(sys.argv[1])
notes = defaultdict(list)
for tr in mid.tracks:
    t, prog, on = 0.0, defaultdict(int), {}
    tempo = 500000
    for msg in tr:
        t += mido.tick2second(msg.time, mid.ticks_per_beat, tempo)
        if msg.type == "set_tempo":
            tempo = msg.tempo
        elif msg.type == "program_change":
            prog[msg.channel] = msg.program
        elif msg.type == "note_on" and msg.velocity > 0:
            on[(msg.channel, msg.note)] = (t, msg.velocity)
        elif msg.type in ("note_off", "note_on"):
            k = (msg.channel, msg.note)
            if k in on:
                s, v = on.pop(k)
                p = 128 if msg.channel == 9 else prog[msg.channel]
                notes[p].append({"t": round(s, 4), "dur": round(max(0.02, t - s), 4), "pitch": msg.note, "amp": round(v / 127, 3)})
json.dump({str(k): v for k, v in notes.items()}, open(sys.argv[2], "w"))
for p, ns in sorted(notes.items(), key=lambda kv: -len(kv[1])):
    ps = sorted(n["pitch"] for n in ns)
    durs = sorted(n["dur"] for n in ns)
    print(f"program {p:3d} {NAMES.get(p, '?'):16s} notes {len(ns):5d}  pitch median {ps[len(ps) // 2]:3d}  "
          f"median length {durs[len(durs) // 2]:.2f}s")
