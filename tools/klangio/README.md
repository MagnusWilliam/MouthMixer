# Klangio strumming transcription (analysis only)

"Joint Transcription of Acoustic Guitar Strumming Directions and Chords" (ISMIR 2025), code and checkpoint from
github.com/Klangio/guitar-strumming-transcription (Apache-2.0). Installed in `~/MouthMixer/tools/klangio` (code + the
134 MB `checkpoints/wc` model; the 900 MB dataset was not downloaded). Needs `torchlibrosa` and `h5py`.

```
THR=0.08 python tools/klangio/run.py guitar.wav out.json   # [{t, action: D|U|X, chord}]
```

On Color Your Night's electric funk guitar (round 16): its strums are real (~92% land on an attack in the intro) but
it finds only half of them, it reported no muted (X) strums, and its chords (major/minor only) matched our chart about
half the time. Its timing was no better than onset detection on the stem (F 0.69-0.71 vs 0.75-0.88). Useful for: each
strum's up/down direction from the audio.
