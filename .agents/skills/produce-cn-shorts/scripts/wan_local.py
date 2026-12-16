"""本地 Wan 2.2 I2V 14B。用 ComfyUI 的 Python 执行。离线生成一组独立的无声镜头。"""
import argparse
import gc
import hashlib
import json
import math
import os
import re
import subprocess as sp
import sys
import tempfile
from fractions import Fraction
from io import BytesIO
from pathlib import Path, PureWindowsPath

# Paths are relative to the corresponding ComfyUI model directories.
MODELS = {
    "text": ("text_encoders", "umt5_xxl_fp8_e4m3fn_scaled.safetensors"),
    "vae": ("vae", "wan_2.1_vae.safetensors"),
    **{k: ("diffusion_models", f"wan2.2_i2v_{k}_noise_14B_fp8_scaled.safetensors")
       for k in ("high", "low")},
    **{f"lora_{k}": ("loras", f"i2v {k}_noise_model.safetensors") for k in ("high", "low")},
}


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def fields(d, keys):
    require(isinstance(d, dict), "需要 JSON 对象")
    extra = d.keys() - set(keys)
    require(not extra, f"不支持参数 {sorted(extra)}")


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as src:
        for block in iter(lambda: src.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_new(path, data):
    with path.open("x", encoding="utf-8") as dst:
        json.dump(data, dst, indent=2, ensure_ascii=False, allow_nan=False)
        dst.write("\n")


def sampling(fast):
    steps, cfg, shift = (4, 1.0, 5.0) if fast else (20, 4.0, 8.0)
    return dict(steps=steps, split=steps // 2, cfg=cfg, shift=shift,
                sampler="euler", scheduler="simple", lora_scale=1.0 if fast else None)


def model_names(job):
    supplied = job.get("models", {})
    fields(supplied, MODELS)
    models = {}
    for key, (directory, default) in MODELS.items():
        if key.startswith("lora") and not job["fast"]:
            continue
        value = supplied.get(key, default)
        require(isinstance(value, str), f"{key} 模型名需要字符串")
        name = Path(value)
        win_name = PureWindowsPath(value)
        require(not win_name.anchor and ".." not in win_name.parts and name.suffix == ".safetensors",
                f"{key} 需指定 {directory} 内的相对 safetensors 文件名")
        if key.endswith(("high", "low")):
            wrong = "low" if key.endswith("high") else "high"
            require(not re.search(rf"{wrong}[-_ ]?noise", name.name, re.I),
                    f"请检查高低噪声匹配 {key} 与 {name}")
        models[key] = str(name)
    for prefix in (["", "lora_"] if job["fast"] else [""]):
        require(Path(models[prefix+"high"]) != Path(models[prefix+"low"]), "高低噪声权重必须分开")
    return models


def validate(job, base):
    fields(job, "shots width height fps fast reserve_gb models stage".split())
    require(job.get("stage") in (None,"trial","production"), "stage 应为 trial 或 production")
    for key, default in [("width", 768), ("height", 432), ("fps", 16)]:
        v = job.setdefault(key, default)
        require(type(v) is int and v > 0 and (key == "fps" or v % 16 == 0),
                f"{key} 必须是正整数，宽高需为 16 的倍数")
    reserve = job.setdefault("reserve_gb", 3.4)
    require(type(reserve) in (int, float) and math.isfinite(reserve) and reserve >= 0,
            "reserve_gb 需要非负数")
    require(type(job.setdefault("fast", True)) is bool, "fast 需要布尔值")
    shots = job["shots"]
    require(isinstance(shots, list) and shots, "shots 应为非空数组")
    require(job.get("stage") != "trial" or len(shots)==1, "试拍任务一次只验证一个镜头")
    used = set()
    for row in shots:
        fields(row, "id start end seconds seed prompt negative".split())
        name = row["id"]
        require(isinstance(name, str) and re.fullmatch(r"[\w-]+", name) and
                not re.fullmatch(r"con|prn|aux|nul|com\d|lpt\d", name, re.I)
                and name.casefold() not in used, f"镜号无效或重复 {name}")
        used.add(name.casefold())
        require(isinstance(row["prompt"], str) and row["prompt"].strip(), f"{name} 缺提示词")
        require(isinstance(row.get("negative", ""), str) and not (job["fast"] and row.get("negative")),
                f"{name} 仅 fast=false 时使用 negative 字符串")
        require(type(row["seed"]) is int and 0 <= row["seed"] < 2**64, f"{name} seed 超出范围")
        seconds = row["seconds"]
        require(type(seconds) in (int, float) and math.isfinite(seconds) and seconds > 0,
                f"{name} seconds 必须为正数")
        # Round upward in units of four frames, including fractional source durations.
        required = Fraction(str(seconds)) * job["fps"]
        row["frames"] = 4 * max(1, math.ceil((required - 1) / 4)) + 1
        for key in ("start", "end"):
            if key == "end" and row.get(key) is None:
                continue
            require(isinstance(row[key], str) and row[key].strip(), f"{name} 缺 {key} 路径")
            p = (base / row[key]).resolve(strict=True)
            require(p.is_file(), f"{name} 非图片文件 {p}")
            row[key] = str(p)
    job["models"] = model_names(job)


def recipe(job, shots):
    return dict(job, shots=[{k: v for k, v in row.items() if k != "frames"} for row in shots])


def plan(job, size):
    shots = [dict(id=row["id"], batch=i // size + 1, frames=row["frames"],
                  requested_seconds=row["seconds"], seconds=row["frames"] / job["fps"])
             for i, row in enumerate(job["shots"])]
    print(json.dumps(dict(mode="plan", width=job["width"], height=job["height"], fps=job["fps"],
                          sampling=sampling(job["fast"]), batch_size=size, shots=shots),
                     ensure_ascii=False, indent=2))


def picture(path):
    from PIL import Image, ImageOps
    with Image.open(path) as im:
        require(getattr(im, "n_frames", 1) == 1, f"需要独立静态关键帧 {path}")
        return ImageOps.exif_transpose(im).convert("RGB")


def preflight(root, job):
    from safetensors import safe_open
    for shot in job["shots"]:
        for key in ("start", "end"):
            if shot.get(key):
                im = picture(shot[key])
                if abs(im.width / im.height * job["height"] / job["width"] - 1) > 0.02:
                    print(f"注意，模型会居中裁剪 {shot['id']} 的 {key}，请复核画幅")
    paths = {}
    for key, name in job["models"].items():
        path = root / "models" / MODELS[key][0] / name
        require(path.is_file(), f"找不到 {key} 模型 {path}")
        paths[key] = path
        with safe_open(str(path), framework="pt", device="cpu") as model:
            keys = model.keys()
            require(keys, f"{path} 没有权重")
            if key in ("high", "low"):
                require("patch_embedding.weight" in keys and
                        model.get_slice("patch_embedding.weight").get_shape() == [5120, 36, 1, 2, 2],
                        f"{name} 不匹配本流程的 Wan 14B I2V")
    for prefix in ("", "lora_"):
        if prefix + "high" in paths:
            require(not paths[prefix+"high"].samefile(paths[prefix+"low"]),
                    "高低噪声不能指向同一权重文件")
    require(b"libx264 " in sp.check_output(["ffmpeg", "-hide_banner", "-encoders"]),
            "FFmpeg 缺少 libx264")
    sp.run(["ffprobe", "-version"], stdout=sp.DEVNULL, check=True)
    return paths


def versions(root, torch):
    import numpy
    import PIL
    import safetensors
    try:
        from comfyui_version import __version__ as comfy_version
    except ImportError:
        comfy_version = None
    modules = ["nodes.py", "comfy_extras/nodes_wan.py", "comfy_extras/nodes_model_advanced.py",
               "comfy/samplers.py", "comfy/sample.py", "comfy/sd.py", "comfy/ldm/wan/model.py"]
    return dict(pipeline="Wan 2.2 I2V 14B", script_sha256=sha256(__file__),
                comfyui=comfy_version, source_sha256={f: sha256(root / f) for f in modules
                                                      if (root / f).is_file()},
                python=sys.version.split()[0], torch=str(torch.__version__), cuda=torch.version.cuda,
                gpu=torch.cuda.get_device_name(), pillow=PIL.__version__, numpy=numpy.__version__,
                safetensors=safetensors.__version__,
                ffmpeg=sp.check_output(["ffmpeg", "-version"]).splitlines()[0].decode(errors="replace"))


def file_stamp(path):
    stat = path.stat()
    return stat.st_size, stat.st_mtime_ns, stat.st_ino


def model_versions(paths):
    stamps = {key: file_stamp(path) for key, path in paths.items()}
    models = {}
    for key, path in paths.items():
        print("核对模型 SHA-256", key, path, flush=True)
        models[key] = dict(file=path.name, bytes=stamps[key][0], sha256=sha256(path))
    for prefix in ("", "lora_"):
        if prefix + "high" in models:
            require(models[prefix+"high"]["sha256"] != models[prefix+"low"]["sha256"],
                    "高低噪声模型内容相同，请核对权重")
    return models, stamps


def record(job, shot, models, runtime):
    inputs = {key: sha256(shot[key]) for key in ("start", "end") if shot.get(key)}
    return dict(schema=1, id=shot["id"], width=job["width"], height=job["height"],
                fps=job["fps"], frames=shot["frames"], seconds=shot["frames"] / job["fps"],
                recipe=recipe(job, [shot]), inputs=inputs, models=models, versions=runtime,
                sampling=sampling(job["fast"]))


def probe(path, info):
    cmd = ["ffprobe", "-v", "error", "-protocol_whitelist", "file", "-f", "mov",
           "-count_frames", "-show_entries",
           "stream=codec_type,codec_name,width,height,avg_frame_rate,nb_read_frames,duration_ts,time_base",
           "-of", "json", str(path)]
    result = sp.run(cmd, capture_output=True, check=True)
    require(not result.stderr.strip(), f"视频解码报错 {path}")
    streams = json.loads(result.stdout)["streams"]
    require(len(streams) == 1, f"需要单路无声视频 {path}")
    video = streams[0]
    frames = int(video["nb_read_frames"])
    require(video["codec_type"] == "video" and video["codec_name"] == "h264"
            and (video["width"], video["height"]) == (info["width"], info["height"])
            and Fraction(video["avg_frame_rate"]) == info["fps"] and frames == info["frames"]
            and int(video["duration_ts"]) * Fraction(video["time_base"]) == Fraction(frames, info["fps"]),
            f"镜头规格、时长或解码帧数不符 {path}")
    return frames


def reuse(output, info):
    name = info["id"]
    pattern = re.compile(rf"{re.escape(name)}(?:-v([0-9]+))?\.wan\.json")
    candidates = [(int(match[1] or 1), path) for path in output.glob(name + "*.wan.json")
                  if (match := pattern.fullmatch(path.name)) and path.is_file() and not path.is_symlink()]
    for _, meta in sorted(candidates, reverse=True):
        video = meta.with_name(meta.name[:-len(".wan.json")] + ".mp4")
        if not video.is_file() or video.is_symlink():
            continue
        try:
            saved = json.loads(meta.read_text(encoding="utf-8"))
            if not isinstance(saved, dict) or saved.get("file") != video.name:
                continue
            # Require the whole single-shot recipe and the same input, model and runtime versions.
            if any(saved.get(k) != v for k, v in info.items()) or sha256(video) != saved.get("sha256"):
                continue
            probe(video, info)
            return video
        except (OSError, ValueError, TypeError, KeyError, ZeroDivisionError, sp.CalledProcessError):
            print("记录或视频损坏，跳过", meta, flush=True)


def publish(temp, output, info):
    frames = probe(temp, info)
    version = 1
    while True:
        stem = info["id"] + (f"-v{version}" if version > 1 else "")
        target, meta = output / (stem + ".mp4"), output / (stem + ".wan.json")
        if not any(p.exists() or p.is_symlink() for p in (target, meta)):
            break
        version += 1
    data = dict(info, file=target.name, sha256=sha256(temp), frames=frames)
    # The temporary file is on the same volume. Never replace an existing take.
    if os.name == "nt":
        temp.rename(target)
    else:
        os.link(temp, target)
    write_new(meta, data)
    print("已输出无声镜头", target, frames, "帧", flush=True)


def encoder_args(job, target):
    # FFmpeg's default movie timescale (1000) rounds odd frame counts at 16 fps.
    # Keep both MP4 clocks exact for all 4n+1 Wan frame counts.
    clock = str(job["fps"] * 1000)
    return ["ffmpeg", "-v", "error", "-nostdin", "-n", "-f", "rawvideo", "-pix_fmt", "rgb24",
            "-s", f"{job['width']}x{job['height']}", "-r", str(job["fps"]), "-i", "-", "-an",
            "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", "-movie_timescale", clock,
            "-video_track_timescale", clock, "-movflags", "+faststart", str(target)]


def encode(frames, shot, job, target):
    import torch
    if frames.ndim == 5:
        frames = frames[0]
    w, h = job["width"], job["height"]
    require(tuple(frames.shape) == (shot["frames"], h, w, 3) and torch.isfinite(frames).all(),
            f"{shot['id']} 解码输出异常")
    with sp.Popen(encoder_args(job, target), stdin=sp.PIPE) as proc:
        for frame in frames:
            proc.stdin.write((frame.clamp(0, 1) * 255 + 0.5).to(torch.uint8).cpu().numpy().tobytes())
    require(proc.returncode == 0 and target.stat().st_size, f"编码失败 {target}")


def run(job, root, output, cli, paths):
    import numpy as np
    import torch
    import comfy.cli_args
    require(torch.cuda.is_available(), "本流程需要能使用 CUDA 的 ComfyUI Python 环境")
    args = comfy.cli_args.args
    args.disable_dynamic_vram = args.disable_pinned_memory = args.disable_all_custom_nodes = True
    args.reserve_vram = job["reserve_gb"]
    import nodes
    import folder_paths
    import comfy.model_management as mm
    from comfy_extras.nodes_wan import WanFirstLastFrameToVideo, WanImageToVideo
    from comfy_extras.nodes_model_advanced import ModelSamplingSD3

    def release():
        mm.unload_all_models()
        gc.collect()
        mm.soft_empty_cache()

    def image(row, key):
        path = row[key]
        data = Path(path).read_bytes()
        require(hashlib.sha256(data).hexdigest() == row["info"]["inputs"][key],
                f"关键帧在运行中变更 {path}")
        return torch.from_numpy(np.array(picture(BytesIO(data)), dtype=np.float32) / 255.0)[None]

    m, shots = job["models"], job["shots"]
    params = sampling(job["fast"])
    steps, cfg, shift = params["steps"], params["cfg"], params["shift"]
    require(Path(nodes.__file__).samefile(root / "nodes.py"), "导入的 nodes 与指定 ComfyUI 不一致")
    for key, path in paths.items():
        actual = folder_paths.get_full_path(MODELS[key][0], m[key])
        require(actual and Path(actual).samefile(path), f"ComfyUI 节点模型与预检路径不一致 {key} {actual}")
    for node, method in [(WanFirstLastFrameToVideo, "execute"), (WanImageToVideo, "execute"),
                         (ModelSamplingSD3, "patch"), (nodes, "common_ksampler"),
                         (nodes.CLIPLoader, "load_clip"), (nodes.CLIPTextEncode, "encode"),
                         (nodes.VAELoader, "load_vae"), (nodes.UNETLoader, "load_unet")]:
        require(callable(getattr(node, method, None)), f"缺少节点接口 {node.__name__}.{method}")
    if job["fast"]:
        require(callable(getattr(nodes.LoraLoaderModelOnly, "load_lora_model_only", None)),
                "快速档需要 LoraLoaderModelOnly.load_lora_model_only")
    print(torch.cuda.get_device_name(), steps, "steps", flush=True)
    if cli.check and not cli.resume:
        print("预检通过。已检查图片、模型文件头、CUDA、节点接口与编解码工具，尚未采样。")
        return
    runtime = versions(root, torch)
    models, stamps = model_versions(paths)

    def check_models():
        for key, path in paths.items():
            require(file_stamp(path) == stamps[key], f"权重在运行中变更 {path}，请重新核对")

    check_models()
    pending = []
    for shot in shots:
        info = record(job, shot, models, runtime)
        hit = reuse(output, info) if cli.resume else None
        if hit:
            print("验证通过，可复用", hit, flush=True)
        else:
            print("待生成", shot["id"], info["frames"], "帧", info["seconds"], "秒", flush=True)
            pending.append(dict(shot, info=info))
    if cli.check:
        print("续跑检查结束，待生成", len(pending), "镜。尚未采样。")
        return
    if not pending:
        return
    if not cli.resume:
        output.mkdir(parents=True, exist_ok=False)
        write_new(output / "render.json", recipe(job, shots))

    def sample_batch(shots):
        clip = nodes.CLIPLoader().load_clip(m["text"], "wan")[0]
        encoder = nodes.CLIPTextEncode()
        for row in shots:
            row["pos"] = encoder.encode(clip, row["prompt"])[0]
            row["neg"] = row["pos"] if cfg == 1 else encoder.encode(clip, row.get("negative", ""))[0]
        del clip
        release()

        vae = nodes.VAELoader().load_vae(m["vae"])[0]
        for row in shots:
            inputs = (row["pos"], row["neg"], vae, job["width"], job["height"], row["frames"], 1)
            start = image(row, "start")
            if row.get("end"):
                pack = WanFirstLastFrameToVideo.execute(*inputs, start_image=start, end_image=image(row, "end"))
            else:
                pack = WanImageToVideo.execute(*inputs, start_image=start)
            row.update(pos=pack[0], neg=pack[1], latent=pack[2])
            del inputs, start, pack
        del vae
        release()

        for stage, key in enumerate(["high", "low"]):
            model = nodes.UNETLoader().load_unet(m[key], "default")[0]
            if job["fast"]:
                model = nodes.LoraLoaderModelOnly().load_lora_model_only(
                    model, m["lora_"+key], params["lora_scale"])[0]
            model = ModelSamplingSD3().patch(model, shift)[0]
            for row in shots:
                print(row["id"], key, flush=True)
                latent = nodes.common_ksampler(
                    model, row["seed"], steps, cfg, params["sampler"], params["scheduler"],
                    row["pos"], row["neg"], row["latent"], disable_noise=stage == 1,
                    start_step=stage * params["split"], last_step=(stage + 1) * params["split"],
                    force_full_denoise=stage == 1)[0]
                row["latent"] = {"samples": latent["samples"].cpu()}
                del latent
            del model
            release()

        vae = nodes.VAELoader().load_vae(m["vae"])[0]
        for row in shots:
            with tempfile.TemporaryDirectory(dir=output, prefix=".wan-") as tmp:
                video = Path(tmp) / "video.mp4"
                encode(vae.decode(row["latent"]["samples"]), row, job, video)
                check_models()
                publish(video, output, row["info"])

    with torch.inference_mode():
        for i in range(0, len(pending), cli.batch_size):
            # Hold conditioning and latents only for this batch.
            batch = [dict(row) for row in pending[i:i + cli.batch_size]]
            print("当前批次", *(r["id"] for r in batch), flush=True)
            try:
                check_models()
                sample_batch(batch)
            finally:
                del batch
                release()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("job", type=Path)
    ap.add_argument("--comfy", type=Path, help="包含 nodes.py 和 models 的 ComfyUI 目录")
    ap.add_argument("--out", type=Path, help="首次生成用新目录，续跑用原目录")
    ap.add_argument("--batch-size", type=int, default=2, help="每批镜数，默认 2")
    ap.add_argument("--resume", action="store_true", help="在已有输出中验证并复用匹配的镜头")
    ap.add_argument("--handoff", type=Path, help="正式制作所用的冻结交接表")
    ap.add_argument("--trial-review", type=Path, help="同版已完成的 Wan 试镜记录，批量制作必填")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--plan", action="store_true", help="仅检查任务字段、文件路径并列出帧数，不加载模型")
    mode.add_argument("--check", action="store_true", help="检查环境与素材，不进行推理")
    cli = ap.parse_args()
    require(cli.batch_size > 0, "--batch-size 需要正整数")
    require(not (cli.plan and cli.resume), "要验证已有输出请用 --check --resume")
    job = json.loads(cli.job.read_text(encoding="utf-8-sig"))
    validate(job, cli.job.resolve().parent)
    if cli.plan:
        plan(job, cli.batch_size)
        return
    if not cli.check and (job.get("stage") == "production" or len(job["shots"]) > 1 or cli.trial_review or cli.handoff):
        require(cli.handoff and cli.trial_review, "正式批次需 --handoff 与 --trial-review，试拍请只放一个镜头")
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from review import trial_record, load_handoff
        approved = trial_record(cli.handoff.resolve(), cli.trial_review.resolve())
        require(approved["route"] == "wan", "批量运行 Wan 前请先复核 Wan 试镜")
        project_ids = {r["id"] for r in load_handoff(cli.handoff)["shots"]}
        require(all(r["id"] in project_ids for r in job["shots"]), "批次含未登记的镜号")
    require(cli.comfy, "请用 --comfy 指定 ComfyUI 目录，或用 --plan 只核对任务")
    root, output = cli.comfy.resolve(strict=True), cli.out.resolve() if cli.out else None
    require((root / "nodes.py").is_file() and (root / "models").is_dir(), f"请核对 ComfyUI 根目录 {root}")
    require(output or (cli.check and not cli.resume), "生成或续跑需要 --out")
    if output:
        scripts = Path(__file__).resolve().parent
        protected = [root]
        if (scripts.parent / "SKILL.md").is_file():
            protected.append(scripts.parent)
        require(all(p != output and p not in output.parents for p in protected),
                "输出请放在 ComfyUI 和技能目录之外")
        if cli.resume:
            require(output.is_dir() and (output / "render.json").is_file(),
                    f"续跑需要原输出目录及其 render.json {output}")
        elif not cli.check:
            require(not output.exists(), f"输出已存在，请用 --resume 核对或指定新目录 {output}")
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false")
    sys.dont_write_bytecode = True
    sys.argv = sys.argv[:1]
    sys.path.insert(0, str(root))
    run(job, root, output, cli, preflight(root, job))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        sys.exit(f"Wan 执行失败 ({type(exc).__name__}) {exc}")
