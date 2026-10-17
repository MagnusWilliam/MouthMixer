"""Klangio strumming transcription (ISMIR 2025, Apache-2.0): strum times, D/U/X (down / up / muted), chord.
Usage: klangio_run.py audio.wav out.json"""
import json
import sys
from pathlib import Path

ROOT = Path.home() / "MouthMixer/tools/klangio"
sys.path.insert(0, str(ROOT))
from klangio.modules.strumming_crnn import HighResStrummingTracking  # noqa: E402

import os  # noqa: E402

model = HighResStrummingTracking(str(ROOT / "checkpoints/wc/step=19000-f1=0.8225.ckpt"), device="cpu",
                                 onset_threshold=float(os.environ.get("THR", "0.3")))
res = model.process_file(sys.argv[1])
out = [{"t": round(float(r.time), 4), "action": r.action, "chord": r.chord} for r in res]
json.dump(out, open(sys.argv[2], "w"))
from collections import Counter  # noqa: E402

print("strums", len(out), Counter(r["action"] for r in out), Counter(r["chord"] for r in out).most_common(8))
