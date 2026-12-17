"""Single and batched offline VoxCPM2 continuations for the TV animation workflow."""
from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
import random
import re
import socket
import subprocess
import sys
import tempfile
import wave

HOME = Path(os.environ.get("VOXCPM2_ROOT") or "E:/AI/AnimeVoiceLocal/VoxCPM2")
DEFAULT_SEED = 1071
OPTIONS = dict(cfg_value=2.0, inference_timesteps=12, max_len=96,
               normalize=False, denoise=False, retry_badcase=True)


def load_model(weights):
    """Keep one set of parameters in the isolated worker (VoxCPM 2.0.3)."""
    from unittest.mock import patch
    import torch
    from voxcpm import VoxCPM
    from voxcpm.model.voxcpm2 import VoxCPM2Model

    original_init = VoxCPM2Model.__init__
    register = torch.nn.Module.register_parameter
    load = VoxCPM2Model.load_state_dict

    def empty_param(module, name, param):
        if param is not None:
            param = torch.nn.Parameter(torch.empty_like(param, device="meta"),
                                       requires_grad=param.requires_grad)
        register(module, name, param)

    def init(model, config, *args, **kwargs):
        config.max_length = 512
        with patch.object(torch.nn.Module, "register_parameter", empty_param):
            original_init(model, config, *args, **kwargs)

    def assign(model, state_dict, **kwargs):
        result = load(model, state_dict, assign=True, **kwargs)
        if result.missing_keys or any(p.is_meta for p in model.parameters()):
            raise ValueError("VoxCPM2 权重加载不完整")
        return result

    with patch.object(VoxCPM2Model, "__init__", init), patch.object(VoxCPM2Model, "load_state_dict", assign):
        return VoxCPM.from_pretrained(str(weights), load_denoiser=False, local_files_only=True,
                                      optimize=False, device="cuda")


def continue_line(model, wav, transcript, text):
    return model.generate(text=text, prompt_wav_path=str(wav), prompt_text=transcript,
                          reference_wav_path=None, **OPTIONS)


def worker():
    def offline(event, args):
        if event in ("socket.connect", "socket.sendto") and args[0].family in (socket.AF_INET, socket.AF_INET6):
            raise RuntimeError("配音仅使用本机 VoxCPM2 和缓存")

    sys.addaudithook(offline)
    import numpy as np
    import soundfile as sf
    import torch

    request = json.load(sys.stdin)
    folder = Path(request["tmp"])
    torch.set_num_threads(4)
    model = load_model(Path.cwd() / "weights")
    for i, row in enumerate(request["takes"]):
        random.seed(row["seed"])
        np.random.seed(row["seed"])
        torch.manual_seed(row["seed"])
        with torch.inference_mode():
            y = continue_line(model, folder / "prompt.wav", request["transcript"], row["text"])
        if y.ndim != 1 or not y.size or not np.isfinite(y).all() or np.max(np.abs(y)) < 1e-4:
            raise ValueError("VoxCPM2 没有返回有效的单声道语音")
        peak = float(np.max(np.abs(y)))
        sf.write(folder / f"{i}.wav", y / max(1., peak / .999), model.tts_model.sample_rate, subtype="PCM_16")


def audio_info(path):
    with wave.open(str(path), "rb") as f:
        sr, n = f.getframerate(), f.getnframes()
        if (sr, f.getnchannels(), f.getsampwidth()) != (48000, 1, 2):
            raise ValueError("需要 48 kHz 单声道 PCM16 音频")
        pcm = f.readframes(n)
        if len(pcm) != 2*n or not any(pcm):
            raise ValueError("音频为空、静音或读取不完整，请核对取样范围")
    return dict(rate=sr, samples=n, seconds=n/sr, sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def prepare_prompt(path, dest, start, end):
    if not path or not Path(path).is_file():
        raise ValueError("角色原声续读需要本地声样 --prompt-wav")
    if any(type(t) not in (float, int) or not math.isfinite(t) for t in (start, end) if t is not None):
        raise ValueError("声样起止时间必须是有限秒数")
    if start is None or start < 0 or (end is not None and end <= start):
        raise ValueError("声样起点须非负，终点须晚于起点")
    trim = f"atrim=start={start}" + (f":end={end}" if end is not None else "")
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-n", "-i", str(Path(path).resolve()),
                    "-af", trim + ",asetpts=PTS-STARTPTS", "-ac", "1", "-ar", "48000",
                    "-c:a", "pcm_s16le", str(dest)], check=True)
    info = audio_info(dest)
    if end is not None and abs((end-start)-info["seconds"]) > .002:
        raise ValueError("声样片段长度与指定范围不一致，请核对结束秒数")
    return dict(info, start=start, end=end if end is not None else start+info["seconds"])


def run(*, prompt_wav, prompt_text, takes, out_dir=None, out=None, start=0., end=None,
        check=False, source="", home=None):
    """Stage a complete batch outside the project. Publish only new WAV and source files."""
    if not isinstance(prompt_text, str) or not prompt_text.strip():
        raise ValueError("请先听写选中声样，以 --prompt-text 提供对应逐字稿")
    if not takes or (out_dir is None and len(takes) != 1):
        raise ValueError("请提供有效的台词列表")
    home = Path(home or HOME).resolve()
    python = home / ".venv/Scripts/python.exe"
    for p in (python, *(home / "weights" / f for f in ("config.json", "model.safetensors",
                                                      "audiovae.pth", "tokenizer.json"))):
        if not p.is_file() or not p.stat().st_size:
            raise FileNotFoundError(p)
    if out_dir is not None and not check and out_dir.exists():
        raise FileExistsError(out_dir)
    requests, outputs = [], []
    for row in takes:
        seed = row.get("seed", DEFAULT_SEED)
        if type(seed) is not int or not 0 <= seed < 2**32:
            raise ValueError("种子需为 32 位无符号整数")
        if not isinstance(row.get("text"), str) or not row["text"].strip():
            raise ValueError("需要新台词")
        if out_dir is not None:
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,60}", row["id"]):
                raise ValueError("试读编号不合法")
            path = out_dir / (row["id"] + ".wav")
        else:
            path = out
        if not check:
            if path is None or path.suffix.lower() != ".wav":
                raise ValueError("--out 应指向新的 WAV 文件")
            if path in outputs or path.exists() or path.with_suffix(".source.json").exists():
                raise FileExistsError(path)
        outputs.append(path)
        requests.append(dict(text=row["text"], seed=seed))
    with tempfile.TemporaryDirectory(prefix="tv-voice-") as tmp:
        folder = Path(tmp)
        info = prepare_prompt(prompt_wav, folder / "prompt.wav", start, end)
        meta = dict(engine="VoxCPM2", mode="continuation", prompt=info, options=OPTIONS,
                    transcript_sha256=hashlib.sha256(prompt_text.strip().encode()).hexdigest())
        if source:
            meta["source"] = source
        if check:
            return dict(meta, check_only=True, takes=len(requests))
        payload = dict(tmp=tmp, transcript=prompt_text.strip(), takes=requests)
        env = dict(os.environ, PYTHONUTF8="1", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                   HF_HUB_DISABLE_TELEMETRY="1", HF_HOME=str(home/"cache/hf"),
                   NUMBA_CACHE_DIR=str(home/"cache/numba"), OMP_NUM_THREADS="4", MKL_NUM_THREADS="4")
        subprocess.run([str(python), "-B", "-I", "-X", "utf8", str(Path(__file__).resolve()), "--worker"],
                       cwd=home, env=env, input=json.dumps(payload).encode(), check=True)
        results = [dict(meta, request=row, output=audio_info(folder/f"{i}.wav"))
                   for i, row in enumerate(requests)]
        if out_dir is not None:
            out_dir.mkdir(parents=True, exist_ok=False)
        else:
            out.parent.mkdir(parents=True, exist_ok=True)
        for i, path in enumerate(outputs):
            with path.open("xb") as f:
                f.write((folder / f"{i}.wav").read_bytes())
            with path.with_suffix(".source.json").open("x", encoding="utf-8") as f:
                json.dump(results[i], f, ensure_ascii=False, indent=2)
                f.write("\n")
        return dict(meta, takes=results) if out_dir is not None else results[0]


if __name__ == "__main__" and sys.argv[1:] == ["--worker"]:
    worker()
