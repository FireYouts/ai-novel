"""Batch audition with local VoxCPM2 continuation or a legacy IndexTTS 2 plan."""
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


def check(plan, engine=None, *, external=False):
    if not isinstance(plan, dict) or not isinstance(plan.get("takes"), list) or not plan["takes"]:
        raise ValueError("需要非空 takes 列表")
    if engine is None:
        # Only pre-voice snapshots with complete Index controls imply the old backend.
        legacy = (not external and "prompt_text" not in plan and
                  all(isinstance(t, dict) and "emotion" in t and "speed" in t
                      for t in plan["takes"]))
        engine = plan.get("engine", "index2" if legacy else "voxcpm2")
    if engine not in ("voxcpm2", "index2"):
        raise ValueError("engine 只能为 voxcpm2 或 index2")
    if not isinstance(plan.get("source"), str) or not plan["source"].strip():
        raise ValueError("需说明声音来源 source")
    if "prompt" in plan or not external:
        if not isinstance(plan.get("prompt"), str) or not plan["prompt"].strip():
            raise ValueError("需要任务内的 prompt 或用 --prompt-wav 提供外部声样")
        prompt = PureWindowsPath(plan["prompt"])
        if prompt.anchor or ".." in prompt.parts or not prompt.name:
            raise ValueError("底稿 prompt 需使用任务内相对路径")
    if engine == "voxcpm2":
        if not isinstance(plan.get("prompt_text"), str) or not plan["prompt_text"].strip():
            raise ValueError("VoxCPM2 原声续读需要声样逐字稿 prompt_text 或 --prompt-text")
        if any(k in plan for k in ("emotion", "speed", "control", "mood")):
            raise ValueError("原声续读不接受额外情绪或语速参数")
    elif external or any(k in plan for k in ("prompt_text", "start", "end")):
        raise ValueError("IndexTTS 2 旧计划只接受任务内底稿，不支持外部声样、逐字稿或选段")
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
        if ("seed" in row or engine == "index2") and (type(seed) is not int or not 0 <= seed < 2**32):
            raise ValueError(f"{name} 需要 32 位无符号整数种子")
        if engine == "voxcpm2":
            if set(row) - {"id", "text", "intent", "seed"}:
                raise ValueError(f"{name} 原声续读只接受 id、text、intent 和可选 seed，不能指定情绪或语速参数")
            continue
        if type(speed) not in (int, float) or not 0 < speed <= sys.float_info.max:
            raise ValueError(f"{name} 试读语速须为有限正数")
        if not isinstance(vec, list) or len(vec) != 8 or not all(
                type(v) in (int, float) and 0 <= v <= 1 for v in vec) or sum(vec) > 1.000001:
            raise ValueError(f"{name} 情绪向量应为八项 0–1 数值，总和不超过 1")
    return engine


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
    check(plan, "index2")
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
    ap.add_argument("--engine", choices=("voxcpm2", "index2"), help="默认 VoxCPM2 原声续读")
    ap.add_argument("--prompt-wav", type=Path, help="本机声样，优先于任务内的 prompt")
    ap.add_argument("--prompt-text", help="与选段对应的声样逐字稿，优先于计划中的 prompt_text")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    root = tv.project(args.task)
    plan = tv.READ(tv.asset(root, args.plan))
    if args.prompt_text is not None:
        plan["prompt_text"] = args.prompt_text
    snapshot = tv.asset(root, "workflow.snapshot.json")
    defaults = tv.READ(snapshot).get("voice", {}) if snapshot.is_file() else {}
    engine = check(plan, args.engine or plan.get("engine", defaults.get("engine")),
                   external=args.prompt_wav is not None)
    dest = tv.asset(root, args.out)
    if engine == "voxcpm2":
        if __package__:
            from . import tv_anime_voxcpm as vox
        else:
            import tv_anime_voxcpm as vox
        source = args.prompt_wav or tv.asset(root, plan["prompt"])
        report = vox.run(prompt_wav=source, prompt_text=plan["prompt_text"], takes=plan["takes"],
                         out_dir=dest, start=plan.get("start", 0.), end=plan.get("end"),
                         check=args.check, source=plan["source"])
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return
    source = tv.asset(root, plan["prompt"])
    info = voice.inspect_wav(source.read_bytes())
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
