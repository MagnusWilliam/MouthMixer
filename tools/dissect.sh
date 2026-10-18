#!/usr/bin/env bash
# Every separation and transcription layer used to dissect a reference song (the Color Your Night method,
# docs/PERSONA_PRODUCTION.md 11): run once per song, in the background (about 30-40 min on CPU).
#   tools/dissect.sh "refrence audio/persona/Pull the Trigger.flac" pull-the-trigger
# Writes ~/MouthMixer/analysis/<slug>/: in/mix.wav, stems_sw/ (BS-RoFormer SW, 6 stems), drumsep/ (MDX23C DrumSep on
# the SW drums), mega_full/mix/ (MVSep Mega BS-RoFormer, 53 stems), ymt3/ (YourMT3+ instrument census of the mix).
set -euo pipefail
SRC="$(cygpath -m "$1")"; SLUG="$2"  # Windows Python needs C:/ paths, not /c/
PY="$HOME/AppData/Local/MouthMixer/venv/Scripts/python.exe"
SEP="$HOME/AppData/Local/MouthMixer/venv/Scripts/audio-separator"
A="$(cygpath -m "$HOME/MouthMixer/analysis/$SLUG")"; M="$(cygpath -m "$HOME/MouthMixer/models")"
HERE="$(cygpath -m "$(cd "$(dirname "$0")" && pwd)")"
mkdir -p "$A/in" "$A/stems_sw" "$A/drumsep" "$A/mega_full" "$A/ymt3"
"$PY" -c "import soundfile as sf, librosa; y, _ = librosa.load(r'''$SRC''', sr=44100, mono=False); sf.write(r'''$A/in/mix.wav''', y.T, 44100)"
echo "[1/4] 6 stems (BS-RoFormer SW)"
"$SEP" "$A/in/mix.wav" -m BS-Roformer-SW.ckpt --model_file_dir "$M/separator" --output_dir "$A/stems_sw" --output_format WAV
for f in "$A/stems_sw"/*.wav; do  # mix_(Drums)_BS-Roformer-SW.wav -> drums.wav
  n=$(basename "$f" | sed -E 's/.*_\(([A-Za-z]+)\).*/\1/' | tr 'A-Z' 'a-z'); [ "$n" != "$(basename "$f")" ] && mv "$f" "$A/stems_sw/$n.wav"
done
echo "[2/4] drum pieces (DrumSep)"
"$SEP" "$A/stems_sw/drums.wav" -m MDX23C-DrumSep-aufr33-jarredou.ckpt --model_file_dir "$M/separator" --output_dir "$A/drumsep" --output_format WAV
echo "[3/4] 53 stems (MVSep Mega)"
(cd "$HOME/MouthMixer/tools/MSST" && "$PY" inference.py --model_type bs_roformer --config_path "$M/msst/mvsep_mega_model_bs_roformer_53_stems.yaml" \
  --start_check_point "$M/msst/mvsep_mega_model_bs_roformer_53_stems_v1.ckpt" --input_folder "$A/in" --store_dir "$A/mega_full" --force_cpu)
echo "[4/4] instrument census (YourMT3+)"
PYTHONIOENCODING=utf-8 "$PY" "$HERE/ymt3/run.py" "$A/ymt3" "$A/in/mix.wav"
"$PY" "$HERE/ymt3/read.py" "$A/ymt3/model_output/mix.mid" "$A/ymt3/mix.json"
echo "DONE $SLUG"
