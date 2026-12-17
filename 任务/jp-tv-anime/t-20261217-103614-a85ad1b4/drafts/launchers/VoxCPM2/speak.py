"""Offline, reference-only VoxCPM2 cloning, with optional performance direction."""
from pathlib import Path
import argparse
import os
import random

ROOT = Path(__file__).resolve().parent
MOODS = {
    "01_surprise": ("明亮惊喜，开心地笑着说，语气轻快", 12041),
    "02_hurt": ("委屈，低声埋怨，尾音轻轻落下", 12042),
    "03_tears": ("强忍着哭泣，带着哭腔，声音哽咽发颤", 12043),
    "04_anger": ("非常愤怒，大声吼出来，急促有力地质问", 12044),
    "05_whisper": ("很小声的耳语，气声轻柔，语速缓慢", 12045),
}

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--reference", required=True, type=Path, help="Clean local reference WAV used with permission")
    ap.add_argument("--text", required=True, help="Words to speak, with punctuation")
    ap.add_argument("--out", required=True, type=Path, help="New 48 kHz WAV file")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--mood", choices=MOODS)
    mode.add_argument("--control", help="Free-form instruction in Chinese or English")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--device", default="cuda", choices=("cpu", "cuda"))
    ap.add_argument("--check", action="store_true", help="Check arguments without synthesizing")
    ap.add_argument("--overwrite", action="store_true")
    a = ap.parse_args()
    ref, out = a.reference.resolve(), a.out.resolve()
    if not ref.is_file() or not a.text.strip():
        ap.error("Please supply a valid local reference file and a non-empty line")
    if out.suffix.lower() != ".wav" or out == ref:
        ap.error("Output must be a distinct .wav file")
    if out.exists() and not a.overwrite:
        ap.error("File exists. Choose another name or add --overwrite")
    if out.exists() and ref.samefile(out):
        ap.error("The output cannot be the reference")
    control, seed = MOODS.get(a.mood, ((a.control or "").strip(), 20261217))
    text = ("(" + control + ")" if control else "") + a.text.strip()
    if a.seed is not None:
        seed = a.seed
    if a.check:
        print(f"Valid request, control={control!r}, seed={seed}, no synthesis.")
        return

    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1",
                      NUMBA_CACHE_DIR=str(ROOT / "cache" / "numba"), TORCH_HOME=str(ROOT / "cache" / "torch"),
                      HF_HOME=str(ROOT / "cache" / "hf"))
    import numpy as np
    import soundfile as sf
    import torch
    from voxcpm import VoxCPM
    model = VoxCPM.from_pretrained(str(ROOT / "weights"), load_denoiser=False,
                                   local_files_only=True, optimize=False, device=a.device)
    random.seed(seed)
    np.random.seed(seed % 2**32)
    torch.manual_seed(seed)
    with torch.inference_mode():
        wav = model.generate(text=text, reference_wav_path=str(ref), normalize=False, denoise=False,
                             cfg_value=2.0, inference_timesteps=12, retry_badcase=True)
    if not np.all(np.isfinite(wav)) or np.max(np.abs(wav)) < 1e-4:
        raise ValueError("Invalid generated waveform")
    out.parent.mkdir(exist_ok=True, parents=True)
    sf.write(str(out), wav, model.tts_model.sample_rate, subtype="FLOAT")
    print(f"{out}  {len(wav) / model.tts_model.sample_rate:.3f} s  seed={seed}")

if __name__ == "__main__":
    main()
