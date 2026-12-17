"""Audition several readings with one offline IndexTTS 2 CPU load."""
import argparse
import json
import os
from pathlib import Path, PureWindowsPath
import random
import re
import socket
import subprocess
import sys
import wave


def check(plan):
    if not isinstance(plan, dict) or not isinstance(plan.get("takes"), list) or not plan["takes"]:
        raise ValueError("需要非空 takes 列表")
    for k in ("source", "prompt"):
        if not isinstance(plan.get(k), str) or not plan[k].strip():
            raise ValueError("需说明底稿相对路径 prompt 与声音来源 source")
    prompt = PureWindowsPath(plan["prompt"])
    if prompt.anchor or ".." in prompt.parts or not prompt.name:
        raise ValueError("底稿 prompt 需使用任务内相对路径")
    names = set()
    for i, row in enumerate(plan["takes"]):
        if not isinstance(row, dict):
            raise ValueError(f"takes[{i}] 需要 JSON 对象")
        name = row.get("id")
        if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,60}", name):
            raise ValueError(f"takes[{i}] 的 id 需以英文字母或数字开头，仅限英文字母、数字、下划线及短横线，最长 61 字符")
        if name.lower() in names or re.fullmatch(r"CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9]", name, re.I):
            raise ValueError(f"takes[{i}] 的 id 不可重复或使用 Windows 保留名称")
        names.add(name.lower())
        if not all(isinstance(row.get(k), str) and row[k].strip() for k in ("text", "intent")):
            raise ValueError(f"{name} 试读需台词和情绪意图")
        seed, speed, vec = row.get("seed"), row.get("speed"), row.get("emotion")
        if type(seed) is not int or not 0 <= seed < 2**32:
            raise ValueError(f"{name} 需要 32 位无符号整数种子")
        if type(speed) not in (int, float) or not 0 < speed <= sys.float_info.max:
            raise ValueError(f"{name} 试读语速须为有限正数")
        if not isinstance(vec, list) or len(vec) != 8 or not all(
                type(v) in (int, float) and 0 <= v <= 1 for v in vec) or sum(vec) > 1.000001:
            raise ValueError(f"{name} 情绪向量应为八项 0–1 数值，总和不超过 1")


def worker():
    def offline(event, args):
        if event in ("socket.connect", "socket.sendto") and args[0].family in (socket.AF_INET, socket.AF_INET6):
            raise RuntimeError("只读本机模型与缓存")
    sys.addaudithook(offline)
    sys.path.insert(0, str(Path.cwd()))
    import torch
    import numpy as np
    from indextts.infer_v2 import IndexTTS2
    import tv_anime_voice as voice

    request = json.load(sys.stdin)
    plan = request["plan"]
    check(plan)
    prompt = Path(request["wav"]).read_bytes()
    info = voice.inspect_wav(prompt)
    torch.set_num_threads(5)
    engine = IndexTTS2(device="cpu", use_cuda_kernel=False, use_fp16=False)
    out = Path(request["folder"])
    for row in plan["takes"]:
        random.seed(row["seed"])
        np.random.seed(row["seed"])
        torch.manual_seed(row["seed"])
        wav = voice.infer(engine, prompt, row)
        result = dict(engine="IndexTTS 2 CPU", reference=info, source=plan["source"],
                      request=row, output=voice.inspect_wav(wav), notice=voice.NOTICE,
                      license="LICENSE-IndexTTS2.txt")
        with (out / (row["id"] + ".wav")).open("xb") as f:
            f.write(wav)
        with (out / (row["id"] + ".source.json")).open("x", encoding="utf8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
            f.write("\n")
        print("AUDITION", row["id"], result["output"]["seconds"], flush=True)


def main():
    if __package__:
        from . import tv_anime as tv, tv_anime_voice as voice
    else:
        import tv_anime as tv, tv_anime_voice as voice
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("task")
    ap.add_argument("--plan", default="drafts/audition.json")
    ap.add_argument("--out", default="inputs/audio/audition")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    root = tv.project(args.task)
    plan = tv.READ(tv.asset(root, args.plan))
    check(plan)
    source = tv.asset(root, plan["prompt"])
    info = voice.inspect_wav(source.read_bytes())
    dest = tv.asset(root, args.out)
    home = voice.HOME.resolve()
    python = home / ".venv/Scripts/python.exe"
    terms = (home / "LICENSE_ZH.txt").read_bytes()
    tv.require(python.is_file() and terms, "找不到 IndexTTS 2 环境或许可")
    if args.check:
        print(json.dumps(dict(prompt=info, takes=len(plan["takes"]))))
        return
    dest.mkdir(exist_ok=False, parents=True)
    (dest / "LICENSE-IndexTTS2.txt").write_bytes(terms)
    env = dict(os.environ, PYTHONUTF8="1", CUDA_VISIBLE_DEVICES="-1", HF_HUB_OFFLINE="1",
               HF_DATASETS_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")
    request = dict(plan=plan, wav=str(source.resolve()), folder=str(dest.resolve()))
    subprocess.run([str(python), "-B", str(Path(__file__).resolve()), "--worker"],
                   input=json.dumps(request).encode(), cwd=home, env=env, check=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"]:
        worker()
    else:
        try:
            main()
        except (ValueError, OSError, wave.Error, EOFError, subprocess.SubprocessError) as err:
            sys.exit(f"TV audition: {err}")
