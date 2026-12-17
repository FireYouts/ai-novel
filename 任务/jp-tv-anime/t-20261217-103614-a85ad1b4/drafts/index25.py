"""用项目合成角色声在本机生成 IndexTTS 2.5 五种情绪的原始干声。

在项目根目录运行（已有样片不会覆盖，重做时用 --task 指向含 inputs 的新目录）。
& E:/AI/AnimeVoiceLocal/Index25/.venv/Scripts/python.exe -B -I -S -u -X utf8 任务/jp-tv-anime/t-20261217-103614-a85ad1b4/drafts/index25.py --device cuda:0
把 --device cuda:0 换为 --check 可离线在 CPU 上检查模型加载，不生成音频。
复用单句（输入文字按原标点，情绪选择只影响向量和语速）。
& E:/AI/AnimeVoiceLocal/Index25/speak.cmd --reference 角色.wav --text "你来啦！" --mood 01_surprise --out 新台词.wav
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import random
import re
import sys
import time
import wave

HOME = Path("E:/AI/AnimeVoiceLocal/Index25")
TASK = Path(__file__).resolve().parents[1]
AXES = ["高兴", "愤怒", "悲伤", "害怕", "厌恶", "忧郁", "惊讶", "平静"]
# 使用 infer_v2_5.infer 直接接收的原始权重，其余比重留给角色自身的表达。
TAKES = {
    "01_surprise": ("你来啦！我还以为，你不来了。", [.46, 0, 0, 0, 0, 0, .34, 0], .96, "高兴和惊讶混合"),
    "02_hurt": ("你来啦……我还以为，你不来了。", [0, 0, .18, 0, 0, .50, 0, .06], 1.04, "忧郁为主，带少量悲伤"),
    "03_tears": ("你来啦……我还以为……你不来了。", [0, 0, .63, .12, 0, .05, 0, 0], 1.08, "近似哭腔，不能指定颤音或换气"),
    "04_anger": ("你来啦？！我还以为，你不来了！", [0, .80, 0, 0, 0, 0, 0, 0], .91, "愤怒，略加快语速"),
    "05_whisper": ("你来啦……我还以为，你不来了。", [0, 0, 0, 0, 0, .09, 0, .68], 1.12, "用平静和慢速近似轻声，无气声或耳语控制项"),
}


def offline(event, args):
    if event in ("socket.connect", "socket.getaddrinfo", "socket.sendto"):
        raise OSError("IndexTTS 本地推理禁止联网")


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def setup(device):
    os.chdir(HOME)
    if device == "cpu":
        os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
    for key, sub in {
        "TEMP": "tmp", "TMP": "tmp", "HF_HOME": ".huggingface", "HF_HUB_CACHE": "checkpoints/hf_cache",
        "TORCH_HOME": "torch-cache", "NUMBA_CACHE_DIR": "numba-cache", "MPLCONFIGDIR": "mplconfig",
        "MODELSCOPE_CACHE": "modelscope", "XDG_CACHE_HOME": "cache",
    }.items():
        os.environ[key] = str(HOME / sub)
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")
    sys.dont_write_bytecode = True
    sys.addaudithook(offline)
    deps = HOME / ".venv/Lib/site-packages"
    if not (deps / "_distutils_hack/__init__.py").is_file() or not (deps / "torch/lib/torch_cpu.dll").is_file():
        # 仅在独立包尚未复制完成时只读导入既有三方依赖，不执行 .pth 或旧项目代码。
        deps = Path("E:/Tool/index-tts-windows/.venv/Lib/site-packages")
    sys.path[:0] = [str(HOME / "src"), str(HOME / "extra-whisper"), str(HOME / "extra-lib"), str(deps)]
    return deps


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", type=Path, default=TASK)
    ap.add_argument("--device", choices=["cpu", "cuda:0"], default="cpu")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--reference", type=Path)
    ap.add_argument("--text")
    ap.add_argument("--mood", choices=list(TAKES))
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    task = args.task.resolve()
    device = "cpu" if args.check else args.device
    dest, result = task / "originals/index25", task / "results/index25.json"
    custom = [args.reference, args.text, args.mood, args.out]
    if any(custom) and not all(custom):
        ap.error("--reference --text --mood --out 应一起指定")
    if args.out:
        ref, output = args.reference.resolve(), args.out.resolve()
        if not ref.is_file() or not args.text.strip() or output.suffix.lower() != ".wav" or output.exists():
            ap.error("请提供有效参考音、非空文字及未被占用的 .wav 输出路径")
        lines = {"source": str(ref), "text": args.text, "emotions": [{"id": args.mood}]}
    elif not args.check:
        ref, lines = task / "inputs/reference.wav", read(task / "inputs/lines.json")
        if [e["id"] for e in lines["emotions"]] != list(TAKES):
            raise ValueError("请核对五条情绪的编号和顺序")
        for text, vec, _, _ in TAKES.values():
            if re.sub(r"[^\w]", "", text) != re.sub(r"[^\w]", "", lines["text"]) or len(vec) != 8:
                raise ValueError("台词或情绪向量有误")
        if result.exists() or any((dest / f"{key}.wav").exists() for key in TAKES):
            raise FileExistsError("请用 --task 指向含 inputs 的新任务目录，保留已有试音")
    deps = setup(device)
    source, model = read(HOME / "source.json"), read(HOME / "checkpoint_info.json")
    module = HOME / "src/indextts/infer_v2_5.py"
    sha = hashlib.sha256(module.read_bytes()).hexdigest()
    if source["tag"] != "v2.5.0" or sha != "333c0c1a140206e18a7bfe286efd9979571e6dc1370a8b2f4a18eef7619ac5d5":
        raise RuntimeError("请重新核对 IndexTTS 2.5 的实际推理源码")
    print("Offline IndexTTS 2.5", device, deps, flush=True)
    import numpy as np
    import torch
    import transformers
    from indextts.infer_v2_5 import IndexTTS2
    torch.set_num_threads(4)
    if device.startswith("cuda") and not torch.cuda.is_available():
        raise RuntimeError("CUDA unavailable")
    engine = IndexTTS2(cfg_path="checkpoints/config.yaml", model_dir="checkpoints", device=device,
                       use_bf16=False, use_cuda_kernel=False, use_qwen_emo=False, use_accel=False)
    if str(engine.cfg.version) != "2.5":
        raise RuntimeError("配置文件不是 2.5")
    print("Loaded IndexTTS", engine.cfg.version, flush=True)
    if args.check:
        return
    report = {
        "model": "IndexTTS 2.5", "entry": "indextts.infer_v2_5.IndexTTS2", "source": source,
        "source_url": "https://github.com/index-tts/index-tts/tree/v2.5.0",
        "entry_sha256": sha, "config_version": str(engine.cfg.version),
        "weights_url": "https://huggingface.co/IndexTeam/IndexTTS-2.5/tree/" + model["sha"],
        "official_sha256": {s["rfilename"]: s["lfs"]["sha256"] for s in model["siblings"]
                            if "lfs" in s and "/" not in s["rfilename"]},
        "auxiliary": read(HOME / "aux.json") if (HOME / "aux.json").exists() else None,
        "device": device, "python": sys.version, "dependencies": str(deps), "torch": torch.__version__,
        "transformers": transformers.__version__, "numpy": np.__version__,
        "reference": lines["source"], "reference_sha256": hashlib.sha256(ref.read_bytes()).hexdigest(),
        "text": lines["text"], "offline": True, "axes": AXES, "emo_alpha": 1.0,
        "use_random": False, "use_emo_text": False, "emo_audio_prompt": None,
        "method": "同一角色参考音和种子。方向用来手动选定八维向量、标点及 duration_factor，不作为口播文字。保留模型原始 PCM，不做增益或变调。",
        "samples": [],
        "copyright": "bilibili IndexTTS2",
        "license_url": "https://github.com/index-tts/index-tts/blob/v2.5.0/LICENSE_ZH.txt",
        "distribution_notice": "该衍生品对原模型所作的任何改动与原模型原始权利人无关，原始权利人对该衍生品不背书、不担保、不承担责任",
        "license_zh": (HOME / "src/LICENSE_ZH.txt").read_text(encoding="utf-8-sig"),
        "license_model": (HOME / "checkpoints/LICENSE").read_text(encoding="utf-8-sig"),
    }
    takes = {}
    for e in lines["emotions"]:
        key = e["id"]
        text, vec, factor, note = TAKES[key]
        if args.out:
            text = args.text
        seed = 20261217
        random.seed(seed)
        np.random.seed(seed)
        torch.manual_seed(seed)
        start = time.monotonic()
        sr, wav = engine.infer(spk_audio_prompt=str(ref), text=text, output_path=None, lang="ZH",
                               emo_vector=vec, emo_alpha=1., use_random=False, use_emo_text=False,
                               duration_factor=factor, text_normalization=True)
        if wav.dtype != np.int16 or wav.ndim != 2 or wav.shape[1] != 1 or not wav.any():
            raise RuntimeError(f"无效的音频 {key}")
        data = io.BytesIO()
        with wave.open(data, "wb") as w:
            w.setparams((1, 2, sr, 0, "NONE", "not compressed"))
            w.writeframes(wav.astype("<i2", copy=False).tobytes())
        if args.out:
            output.parent.mkdir(parents=True, exist_ok=True)
            with output.open("xb") as fh:
                fh.write(data.getvalue())
            print(output, note, report["distribution_notice"])
            return
        samples = wav.astype(float) / 32768
        filename = dest / f"{key}.wav"
        takes[filename] = data.getvalue()
        entry = {**e, "spoken_text": text, "emo_vector": vec, "duration_factor": factor,
                 "note": note, "seed": seed, "file": filename.relative_to(task).as_posix(),
                 "seconds": round(len(wav) / sr, 4), "sample_rate": sr, "n_samples": len(wav),
                 "peak": round(float(np.abs(samples).max()), 5),
                 "rms_dbfs": round(float(10 * np.log10(np.mean(samples ** 2))), 2),
                 "elapsed_sec": round(time.monotonic() - start, 3),
                 "sha256": hashlib.sha256(takes[filename]).hexdigest()}
        report["samples"].append(entry)
        print(key, entry["seconds"], "s", flush=True)
    dest.mkdir(parents=True, exist_ok=True)
    result.parent.mkdir(parents=True, exist_ok=True)
    for name, data in takes.items():
        with name.open("xb") as fh:
            fh.write(data)
    with result.open("x", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, ensure_ascii=False)
        fh.write("\n")


if __name__ == "__main__":
    main()
