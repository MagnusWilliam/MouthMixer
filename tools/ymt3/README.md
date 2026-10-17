# YourMT3+ (multi-instrument transcription, analysis only)

Transcribes audio to MIDI with an instrument on every note (acoustic vs electric piano, organ, guitar, bass,
strings, voice, drums). Used on Color Your Night to tell the two keyboards apart (round 13).

- Code: Hugging Face Space `mimbres/YourMT3-cpu` (Apache-2.0; the GitHub repo is GPL-3.0). Weights: `mimbres/YourMT3`
  (Apache-2.0). Installed in `~/MouthMixer/tools/YourMT3` with one checkpoint, `YPTF.MoE+Multi (noPS)` (562 MB).
- Needs in the MouthMixer venv: `lightning`, `deprecated`, and **`transformers==4.40.2`** (4.49 changed the T5
  attention cache it relies on; 5.x removed a helper it imports).
- `run.py` works around: wandb (stubbed; training only), `torchaudio.load` (now needs torchcodec; soundfile is used),
  and PyTorch's safe checkpoint loading (only numpy array plumbing and YourMT3's own classes are allow-listed; anything
  else stops the run).

```
PYTHONIOENCODING=utf-8 python tools/ymt3/run.py OUT_DIR clip.wav [...]   # -> OUT_DIR/model_output/clip.mid
python tools/ymt3/read.py OUT_DIR/model_output/clip.mid clip.json       # notes by GM program + a summary
```

About 1 s of CPU per second of audio. It hears too few guitar notes in a strummed part (92 in 90 s) to transcribe
the guitar, but it is the best tool here for *which instrument* a note belongs to.
