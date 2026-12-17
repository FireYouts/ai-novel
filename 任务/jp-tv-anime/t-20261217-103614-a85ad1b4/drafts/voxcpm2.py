"""Offline controllable cloning. Run in PowerShell from the project root.

& E:/AI/AnimeVoiceLocal/VoxCPM2/.venv/Scripts/python.exe -X utf8 "任务/jp-tv-anime/t-20261217-103614-a85ad1b4/drafts/voxcpm2.py"

Append --only 03_tears to rerender one take. For a relocated installation,
set VOXCPM2_ROOT to the directory containing weights/ and huggingface.co.json.
"""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import random
import time

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = Path(os.environ.get("VOXCPM2_ROOT", "E:/AI/AnimeVoiceLocal/VoxCPM2"))
os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                  HF_HUB_DISABLE_TELEMETRY="1", NUMBA_CACHE_DIR=str(RUNTIME / "cache" / "numba"))

import numpy as np
import soundfile as sf
import torch
from voxcpm import VoxCPM

# Deliveries are directions, not spoken lines. Only punctuation varies in the spoken text.
TAKES = {
    "01_surprise": ("明亮惊喜，开心地笑着说，语气轻快", "你来啦！我还以为，你不来了。", 12041),
    "02_hurt": ("委屈，低声埋怨，尾音轻轻落下", "你来啦……我还以为，你不来了。", 12042),
    "03_tears": ("强忍着哭泣，带着哭腔，声音哽咽发颤", "你来啦……我还以为……你不来了。", 12043),
    "04_anger": ("非常愤怒，大声吼出来，急促有力地质问", "你来啦！我还以为，你不来了！", 12044),
    "05_whisper": ("很小声的耳语，气声轻柔，语速缓慢", "你来啦。我还以为……你不来了。", 12045),
}
OPTIONS = dict(cfg_value=2.0, inference_timesteps=12, max_len=96, normalize=False,
               denoise=False, retry_badcase=True, retry_badcase_max_times=3)

def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def words(text):
    return "".join(c for c in text if c.isalnum())

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", nargs="+", choices=TAKES)
    args = parser.parse_args()
    reference = ROOT / "inputs" / "reference.wav"
    lines = json.loads((ROOT / "inputs" / "lines.json").read_text(encoding="utf-8-sig"))
    destination = ROOT / "originals" / "voxcpm2"
    destination.mkdir(parents=True, exist_ok=True)
    report = ROOT / "results" / "voxcpm2.json"
    report.parent.mkdir(parents=True, exist_ok=True)
    weights = RUNTIME / "weights"
    if not (weights / "model.safetensors").is_file():
        raise FileNotFoundError(weights)
    if not torch.cuda.is_available():
        raise RuntimeError("This audition used the CUDA runtime")
    meta = {
        "model": "openbmb/VoxCPM2",
        "revision": json.loads((RUNTIME / "huggingface.co.json").read_text(encoding="utf8"))["sha"],
        "mode": "Controllable Voice Cloning", "device": torch.cuda.get_device_name(0),
        "python": platform.python_version(),
        "versions": {name: importlib.metadata.version(name) for name in
                     ("voxcpm", "torch", "torchaudio", "transformers", "librosa", "soundfile")},
        "reference": "inputs/reference.wav", "reference_sha256": digest(reference),
        "reference_seconds": sf.info(reference).duration,
        "transcript_conditioning": False, "load_denoiser": False, "optimize": False,
        "weights": {p.name: digest(p) for p in (weights / "model.safetensors", weights / "audiovae.pth")},
        "text": lines["text"], "options": OPTIONS, "takes": [],
    }
    old = {}
    if args.only and report.exists():
        prior = json.loads(report.read_text(encoding="utf8"))
        for k in ("model", "reference_sha256", "weights", "options", "text", "versions"):
            if prior[k] != meta[k]:
                raise ValueError(f"Rebuild all takes after changing {k}")
        old = {row["id"]: row for row in prior["takes"]}
    model = VoxCPM.from_pretrained(str(weights), load_denoiser=False, local_files_only=True,
                                   optimize=False, device="cuda")
    sr = model.tts_model.sample_rate
    for row in lines["emotions"]:
        key = row["id"]
        if args.only and key not in args.only:
            if key in old:
                meta["takes"].append(old[key])
            continue
        direction, text, seed = TAKES[key]
        if words(text) != words(lines["text"]):
            raise ValueError(f"Line mismatch for {key}")
        prompt = f"({direction}){text}"
        random.seed(seed)
        np.random.seed(seed)
        torch.manual_seed(seed)
        torch.cuda.reset_peak_memory_stats()
        print(key, prompt, flush=True)
        start = time.perf_counter()
        with torch.inference_mode():
            audio = model.generate(text=prompt, reference_wav_path=str(reference), **OPTIONS)
        elapsed = time.perf_counter() - start
        if not np.all(np.isfinite(audio)) or np.max(np.abs(audio)) < 1e-4:
            raise ValueError(f"Invalid audio for {key}")
        output = destination / f"{key}.wav"
        sf.write(str(output), audio, sr, subtype="FLOAT")
        take = {
            "id": key, "label": row["label"], "instruction": direction, "spoken": text,
            "model_input": prompt, "seed": seed, "file": output.relative_to(ROOT).as_posix(),
            "sha256": digest(output), "sample_rate": sr, "format": "mono float32 WAV",
            "seconds": round(len(audio) / sr, 4), "peak": round(float(np.max(np.abs(audio))), 5),
            "render_seconds": round(elapsed, 3), "max_allocated_mib": round(torch.cuda.max_memory_allocated() / 2**20),
        }
        meta["takes"].append(take)
        print(take, flush=True)
    report.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf8")

if __name__ == "__main__":
    main()
