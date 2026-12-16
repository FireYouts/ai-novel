"""Windows Mandarin SAPI reference -> local IndexTTS 2 dry dialogue WAV."""
from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import math
import os
from pathlib import Path
import random
import socket
import subprocess
import sys
import wave


HOME = Path(os.getenv("INDEXTTS_HOME") or r"E:\Tool\index-tts-windows")
EMOTION = [.16, .08, 0, .10, 0, 0, .42, 0]
NOTICE = "该衍生品对原模型所作的任何改动与原模型原始权利人无关，原始权利人对该衍生品不背书、不担保、不承担责任。"
SAPI = r"""
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
Add-Type -AssemblyName System.Speech
$request = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String([Console]::ReadLine())) | ConvertFrom-Json
$tts = New-Object System.Speech.Synthesis.SpeechSynthesizer
$buffer = [IO.MemoryStream]::new()
try {
    $tts.SelectVoice($request.voice)
    if ($tts.Voice.Name -ne $request.voice -or $tts.Voice.Culture.Name -ne 'zh-CN') {
        throw 'Select an installed zh-CN desktop voice'
    }
    $tts.SetOutputToWaveStream($buffer)
    $tts.Rate = 0
    $tts.Speak([string]$request.text)
    $tts.SetOutputToNull()
    [Console]::Write([Convert]::ToBase64String($buffer.ToArray()))
} finally {
    $tts.Dispose()
    $buffer.Dispose()
}
"""


def sapi(text, voice):
    # Never interpolate dialogue into a shell command. SAPI reads plain text.
    payload = json.dumps(dict(text=text, voice=voice), ensure_ascii=False).encode()
    command = base64.b64encode(SAPI.encode("utf-16le")).decode()
    data = subprocess.check_output(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", command],
        input=base64.b64encode(payload)+b"\n", timeout=90)
    return base64.b64decode(data.strip(), validate=True)


def inspect_wav(data):
    with wave.open(io.BytesIO(data), "rb") as stream:
        count, sr = stream.getnframes(), stream.getframerate()
        pcm = stream.readframes(count)
        if (stream.getnchannels() != 1 or stream.getsampwidth() != 2 or sr < 16000
                or len(pcm) != 2*count or not any(pcm)):
            raise ValueError("需要有效的 16 位单声道非静音 WAV")
    return dict(sha256=hashlib.sha256(data).hexdigest(), rate=sr, samples=count,
                seconds=count/sr)


def infer(engine, prompt, request):
    # This local build loads the same prompt twice at different sampling rates.
    # Rewind the in-memory WAV before each pass. Never persist the prompt.
    load = engine._load_and_cut_audio

    def rewind(stream, *args, **kwargs):
        stream.seek(0)
        return load(stream, *args, **kwargs)

    engine._load_and_cut_audio = rewind
    try:
        rate, data = engine.infer(spk_audio_prompt=io.BytesIO(prompt), text=request["text"],
                                  output_path=None, emo_vector=request["emotion"],
                                  use_random=False, speed=request["speed"])
    finally:
        engine._load_and_cut_audio = load
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as stream:
        stream.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        stream.writeframes(data.tobytes())
    return buffer.getvalue()


def worker():
    def offline(event, args):
        if event in ("socket.connect", "socket.sendto") and args[0].family in (socket.AF_INET, socket.AF_INET6):
            raise RuntimeError("已拦截联网请求，请检查本机 IndexTTS 2 缓存")

    sys.addaudithook(offline)
    sys.path.insert(0, str(Path.cwd()))
    import numpy as np
    from indextts.infer_v2 import IndexTTS2
    import torch

    request = json.load(sys.stdin)
    torch.set_num_threads(5)
    engine = IndexTTS2(device="cpu", use_fp16=False, use_cuda_kernel=False)
    seed = request["seed"]
    np.random.seed(seed)
    torch.manual_seed(seed)
    random.seed(seed)
    data = infer(engine, base64.b64decode(request["prompt"]), request)
    print("\nTV_WAV="+base64.b64encode(data).decode())


def synth(home, python, prompt, request):
    env = dict(os.environ, PYTHONUTF8="1", CUDA_VISIBLE_DEVICES="-1", HF_HUB_OFFLINE="1",
               HF_DATASETS_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")
    payload = dict(request, prompt=base64.b64encode(prompt).decode())
    output = subprocess.check_output([str(python), "-B", str(Path(__file__).resolve()), "--worker"],
                                     cwd=home, env=env, input=json.dumps(payload).encode())
    _, marker, encoded = output.rpartition(b"TV_WAV=")
    if not marker:
        raise ValueError("IndexTTS 2 未返回音频")
    return base64.b64decode(encoded.strip(), validate=True)


def render(home, text, prompt_text, out, voice="Microsoft Huihui Desktop",
           emotion=EMOTION, seed=1270, speed=1., check=False):
    if not text.strip() or not prompt_text.strip() or not voice.strip():
        raise ValueError("需填写原台词、底稿文本和本机音色")
    if not math.isfinite(speed) or speed <= 0 or not 0 <= seed < 2**32:
        raise ValueError("语速应为正数，种子须为 32 位无符号整数")
    if len(emotion) != 8 or not all(0 <= x <= 1 for x in emotion):
        raise ValueError("需要 8 项 0 至 1 的情绪权重")
    home = Path(home).resolve()
    python = home / ".venv/Scripts/python.exe"
    license_path = home / "LICENSE_ZH.txt"
    for name in (python, license_path, home / "indextts/infer_v2.py", home / "checkpoints/config.yaml",
                 home / "checkpoints/gpt.pth", home / "checkpoints/s2mel.pth"):
        if not name.is_file() or not name.stat().st_size:
            raise FileNotFoundError(name)
    if not (home / "checkpoints/hf_cache").is_dir():
        raise FileNotFoundError(home / "checkpoints/hf_cache")
    if not check:
        if out is None or out.suffix.lower() != ".wav":
            raise ValueError("生成时 --out 需指向新 WAV 文件")
        metadata = out.with_suffix(".source.json")
        notice = out.parent / "LICENSE-IndexTTS2.txt"
        for path in (out, metadata):
            if path.exists():
                raise FileExistsError(path)
        terms = license_path.read_bytes()
        if notice.exists() and notice.read_bytes() != terms:
            raise ValueError("现有许可与本机不同，请换目录保留原版")
    prompt = sapi(prompt_text, voice)
    request = dict(text=text, seed=seed, emotion=emotion, speed=speed)
    info = dict(engine="bilibili IndexTTS 2", device="cpu", voice=voice, prompt_text=prompt_text,
                prompt=inspect_wav(prompt), request=request, check_only=check)
    if check:
        return info
    data = synth(home, python, prompt, request)
    info.update(output=inspect_wav(data), notice=NOTICE, license=notice.name)
    out.parent.mkdir(parents=True, exist_ok=True)
    if not notice.exists():
        with notice.open("xb") as f:
            f.write(terms)
    with out.open("xb") as f:
        f.write(data)
    with metadata.open("x", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return info


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--text", required=True)
    parser.add_argument("--prompt-text", required=True)
    parser.add_argument("--voice", default="Microsoft Huihui Desktop")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--home", type=Path, default=HOME)
    parser.add_argument("--emotion", type=float, nargs=8, default=EMOTION)
    parser.add_argument("--seed", type=int, default=1270)
    parser.add_argument("--speed", type=float, default=1.)
    parser.add_argument("--check", action="store_true", help="检查文件与 SAPI，不载入大模型或写入音频")
    print(json.dumps(render(**vars(parser.parse_args())), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"]:
        worker()
    else:
        try:
            main()
        except (ValueError, OSError, wave.Error, EOFError, subprocess.SubprocessError) as err:
            sys.exit(f"TV voice: {err}")
