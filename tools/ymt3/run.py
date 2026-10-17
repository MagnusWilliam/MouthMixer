"""Run YourMT3+ (YPTF.MoE+Multi noPS, Apache-2.0 weights) on audio files -> MIDI with an instrument per note.
Usage: ymt3_run.py OUT_DIR file1.wav [file2.wav ...]"""
import os
import sys
import time
import types
from pathlib import Path

ROOT = Path.home() / "MouthMixer/tools/YourMT3"
sys.path[:0] = [str(ROOT), str(ROOT / "amt/src")]


class _Anything:  # wandb is imported and its log objects built, but only training uses them
    def __init__(self, *a, **k):
        pass

    def __getattr__(self, name):
        return _Anything()

    def __call__(self, *a, **k):
        return _Anything()


_wandb = types.ModuleType("wandb")
def _wandb_attr(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return _Anything


_wandb.__getattr__ = _wandb_attr
sys.modules.setdefault("wandb", _wandb)
import pytorch_lightning.loggers as _plog  # noqa: E402


from pytorch_lightning.loggers.logger import Logger as _Logger  # noqa: E402


class _NoLogger(_Logger):
    """The setup builds a training logger (wandb) even to transcribe; this one records nothing."""

    def __init__(self, *a, **k):
        super().__init__()
        self._exp = types.SimpleNamespace(config=types.SimpleNamespace(update=lambda *a, **k: None))

    name = property(lambda self: "none")
    version = property(lambda self: "0")
    experiment = property(lambda self: self._exp)

    def log_metrics(self, *a, **k):
        pass

    def log_hyperparams(self, *a, **k):
        pass


_plog.WandbLogger = _NoLogger


out_dir = Path(sys.argv[1])
out_dir.mkdir(parents=True, exist_ok=True)
os.chdir(ROOT)  # the checkpoint paths are relative to the repo
import model_helper as MH  # noqa: E402
import torch  # noqa: E402
from utils.task_manager import TaskManager  # noqa: E402

torch.serialization.add_safe_globals([TaskManager])  # the checkpoint's own task class


def _allow_checkpoint_globals(path):
    """weights_only loading, allowing only numpy array plumbing and YourMT3's own config/utils classes; anything
    else (an arbitrary callable) stops the run."""
    import importlib
    import re

    for _ in range(40):
        try:
            torch.load(path, map_location="cpu", weights_only=True)
            return
        except Exception as e:  # noqa: BLE001
            m = re.search(r"Unsupported global: GLOBAL ([\w.]+)", str(e)) or re.search(r"but got <class '([\w.]+)'>", str(e))
            if not m:
                raise
            full = m.group(1)
            mod, _, name = full.rpartition(".")
            if not (mod.split(".")[0] in ("numpy", "utils", "config", "collections", "builtins")):
                raise RuntimeError(f"checkpoint wants {full}: not allowed") from None
            torch.serialization.add_safe_globals([(getattr(importlib.import_module(mod), name), full)])  # by the name it is saved under
            print("allowed", full, flush=True)


_allow_checkpoint_globals(str(ROOT / "amt/logs/2024/mc13_256_g4_all_v7_mt3f_sqr_rms_moe_wf4_n8k2_silu_rope_rp_b36_nops/checkpoints/last.ckpt"))

args = ["mc13_256_g4_all_v7_mt3f_sqr_rms_moe_wf4_n8k2_silu_rope_rp_b36_nops@last.ckpt", "-p", "2024", "-tk",
        "mc13_full_plus_256", "-dec", "multi-t5", "-nl", "26", "-enc", "perceiver-tf", "-sqr", "1", "-ff", "moe", "-wf", "4",
        "-nmoe", "8", "-kmoe", "2", "-act", "silu", "-epe", "rope", "-rp", "1", "-ac", "spec", "-hop", "300", "-atc", "1",
        "-pr", "32"]
model = MH.load_model_checkpoint(args=args)
import soundfile as _sf  # noqa: E402
import torchaudio  # noqa: E402


def _load(uri, *a, **k):  # torchaudio's loader now needs torchcodec; soundfile reads the same files
    x, sr = _sf.read(str(uri), always_2d=True, dtype="float32")
    return torch.from_numpy(x.T.copy()), sr


torchaudio.load = _load
MH.torchaudio.load = _load
os.chdir(out_dir)
for f in sys.argv[2:]:
    t0 = time.time()
    mid = MH.transcribe(model, {"filepath": f, "track_name": Path(f).stem})
    print("done", f, "->", Path(mid).resolve(), f"{time.time() - t0:.0f}s", flush=True)
