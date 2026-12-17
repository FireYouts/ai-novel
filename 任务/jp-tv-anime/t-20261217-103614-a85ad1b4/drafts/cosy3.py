"""Run from the project root in PowerShell, in the independent E: environment.

& E:/AI/AnimeVoiceLocal/Cosy3/.venv/Scripts/python.exe -B -X utf8 "任务/jp-tv-anime/t-20261217-103614-a85ad1b4/drafts/cosy3.py"
& E:/AI/AnimeVoiceLocal/Cosy3/speak.cmd --reference "my.wav" --text "早上好。" --mood 01_surprise --out "test.wav"

The default run auditions all five lines and refuses to overwrite a prior take.
Use --device cpu for CPU, or --check to verify local weights without model loading.
Set COSY3_HOME to relocate the runtime, including src/, manifest.json and weights.
"""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import socket
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
HOME = Path(os.environ.get("COSY3_HOME", "E:/AI/AnimeVoiceLocal/Cosy3")).resolve()
SOURCE = HOME / "src"
MODEL = "Fun-CosyVoice3-0.5B-2512"
WEIGHTS = HOME / MODEL
REVISION = "29e01c4e8d000f4bcd70751be16fa94bf3d85a18"
CODE = "06becc8476ae40d1cb9afe8143e7311e650a301c"
MATCHA = "dd9105b34bf2be2230f4aa1e4769fb586a3c824e"

# Four official control strings. Both hurt and tears use sadness, with different
# timing, text punctuation and sampling. These do not guarantee crying or whisper.
TAKES = {
    "01_surprise": ("请非常开心地说一句话。", "你来啦！我还以为，你不来了。", 1.00, 12041),
    "02_hurt": ("请非常伤心地说一句话。", "你来啦……我还以为，你不来了。", 0.97, 12042),
    "03_tears": ("请非常伤心地说一句话。", "你来啦……我还以为……你不来了。", 0.91, 12043),
    "04_anger": ("请非常生气地说一句话。", "你来啦！我还以为，你不来了！", 1.05, 12044),
    "05_whisper": ("Please say a sentence in a very soft voice.", "你来啦。我还以为……你不来了。", 0.92, 12045),
}


def digest(path, git=False):
    h = hashlib.sha1() if git else hashlib.sha256()
    if git:
        h.update(f"blob {path.stat().st_size}\0".encode())
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify():
    for directory, expected in ((SOURCE, CODE), (SOURCE / "third_party/Matcha-TTS", MATCHA)):
        if subprocess.check_output(["git", "-C", str(directory), "rev-parse", "HEAD"], text=True).strip() != expected:
            raise ValueError(f"Unexpected source revision in {directory}")
    manifest = json.loads((HOME / "manifest.json").read_text(encoding="utf8"))
    hashes = {}
    for row in manifest:
        name = row["path"]
        if row["type"] != "file" or name.startswith("asset/") or name in (
                "llm.rl.pt", "flow.decoder.estimator.fp32.onnx", "speech_tokenizer_v3.batch.onnx", ".gitattributes"):
            continue
        path = WEIGHTS / name
        oid = row.get("lfs", row)["oid"]
        if path.stat().st_size != row["size"] or digest(path, git="lfs" not in row) != oid:
            raise ValueError(f"Unexpected model artifact {path}")
        if "lfs" in row:
            hashes[name] = oid
    return hashes


def offline(event, details):
    if event in {"socket.connect", "socket.sendto"} and details[0].family in {socket.AF_INET, socket.AF_INET6}:
        raise RuntimeError("CosyVoice inference must remain local")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--device", choices=("cpu", "cuda"), default="cuda")
    p.add_argument("--check", action="store_true")
    p.add_argument("--reference", type=Path, default=ROOT / "inputs/reference.wav")
    p.add_argument("--text")
    p.add_argument("--out", type=Path)
    p.add_argument("--mood", choices=TAKES)
    args = p.parse_args()
    if any((args.text, args.out, args.mood)) and not all((args.text, args.out, args.mood)):
        p.error("Specify --text, --out and --mood together")
    if args.out and args.out.suffix.lower() != ".wav":
        p.error("Output must be a new .wav")
    if args.device == "cpu":
        os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1",
                      MODELSCOPE_CACHE=str(HOME / "cache/ms"), HF_HOME=str(HOME / "cache/hf"),
                      MPLCONFIGDIR=str(HOME / "cache/mpl"), NUMBA_CACHE_DIR=str(HOME / "cache/numba"))
    sys.path[:0] = [str(SOURCE), str(SOURCE / "third_party/Matcha-TTS")]
    sys.addaudithook(offline)
    weights = verify()
    if args.check:
        print("Verified", MODEL, REVISION, weights)
        return
    if args.out:
        lines = dict(text=args.text, emotions=[dict(id=args.mood, label=args.mood)])
        report = args.out.with_suffix(".json")
    else:
        lines = json.loads((ROOT / "inputs/lines.json").read_text(encoding="utf-8-sig"))
        report = ROOT / "results/cosy3.json"
    paths = [args.out or ROOT / f"originals/cosy3/{row['id']}.wav" for row in lines["emotions"]]
    for dest in paths + [report]:
        if dest.exists():
            raise FileExistsError(dest)
        dest.parent.mkdir(exist_ok=True, parents=True)
    import numpy as np
    import soundfile as sf
    import torch
    from cosyvoice.cli.cosyvoice import CosyVoice3
    from cosyvoice.utils.common import instruct_list, set_all_random_seed

    torch.set_num_threads(5)
    if args.device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA is unavailable. Set --device cpu for CPU.")
    start = time.perf_counter()
    model = CosyVoice3(str(WEIGHTS), fp16=False, load_trt=False, load_vllm=False)
    sr = model.sample_rate
    meta = dict(model=f"FunAudioLLM/{MODEL}", revision=REVISION, repository="https://github.com/FunAudioLLM/CosyVoice",
                mode="CosyVoice3.inference_instruct2", code=CODE, matcha=MATCHA, weights=weights,
                home=HOME.as_posix(), executable=sys.executable, python=platform.python_version(),
                device=torch.cuda.get_device_name(0) if args.device == "cuda" else "cpu",
                versions={k: importlib.metadata.version(k) for k in ("torch", "torchaudio", "transformers",
                          "onnxruntime", "hyperpyyaml", "soundfile", "pyworld-prebuilt", "openai-whisper")},
                tokenizer_execution=model.frontend.speech_tokenizer_session.get_providers(),
                reference=args.reference.name if args.out else "inputs/reference.wav",
                reference_sha256=digest(args.reference), reference_seconds=sf.info(str(args.reference)).duration,
                text=lines["text"], options=dict(stream=False, text_frontend=False, fp16=False, load_trt=False),
                notes="使用基础 llm.pt、4 秒角色音色和官方风格指令。委屈和哭腔共用伤心提示，用停顿、语速和随机种子区分。耳语用 very soft voice 近似。" if not args.out else "Local synthesis",
                load_seconds=round(time.perf_counter() - start, 3), takes=[])
    for row, path in zip(lines["emotions"], paths):
        control, text, speed, seed = TAKES[row["id"]]
        spoken = args.text or text
        if [c for c in spoken if c.isalnum()] != [c for c in lines["text"] if c.isalnum()]:
            raise ValueError("Line mismatch")
        prompt = f"You are a helpful assistant. {control}<|endofprompt|>"
        if prompt not in instruct_list:
            raise ValueError("Invalid instruction")
        set_all_random_seed(seed)
        if args.device == "cuda":
            torch.cuda.reset_peak_memory_stats()
        t0 = time.perf_counter()
        blocks = [out["tts_speech"].float().detach().cpu().flatten() for out in model.inference_instruct2(
            spoken, prompt, str(args.reference), stream=False, speed=speed, text_frontend=False)]
        audio = torch.cat(blocks).numpy()
        duration = time.perf_counter() - t0
        if not np.isfinite(audio).all() or np.max(np.abs(audio)) < 1e-4:
            raise ValueError(f"Invalid audio for {row['id']}")
        with path.open("xb") as wav:
            sf.write(wav, audio, sr, format="WAV", subtype="FLOAT")
        take = dict(id=row["id"], label=row["label"], instruction=prompt, spoken=spoken, seed=seed,
                    speed=speed, file=path.name if args.out else path.relative_to(ROOT).as_posix(),
                    sha256=digest(path), sample_rate=sr, format="mono float32 WAV",
                    seconds=round(len(audio)/sr, 4), peak=round(float(np.max(np.abs(audio))), 5),
                    render_seconds=round(duration, 3))
        if args.device == "cuda":
            take["max_allocated_mib"] = round(torch.cuda.max_memory_allocated()/2**20)
        meta["takes"].append(take)
        print(take, flush=True)
    meta["total_seconds"] = round(time.perf_counter()-start, 3)
    with report.open("x", encoding="utf8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
