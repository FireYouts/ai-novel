"""Local ComfyUI H3 FL2VA, one isolated worker per take; no HTTP or GUI."""
from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace


COMFY = Path(r"E:\ComfyUI-aki-v1\ComfyUI-aki-v1.7\ComfyUI")
MODELS = {
    "dit": ("diffusion_models", "minimax_h3_fl2va_pruned-w4a8_convrot_pruned.safetensors", "adaln_t_table"),
    "video": ("vae", "minimax_h3_video_vae_int8_convrot.safetensors", "decoder.mask_token"),
    "audio": ("vae", "minimax_h3_audio_vae_fp32.safetensors", "latents_mean"),
    "encoder": ("text_encoders", "qwen3vl_4b_int4_convrot.safetensors", "model.visual.merger.linear_fc2.weight"),
    "projection": ("clip_projections", "mmh3-4b-ClipProj-v3.1-mlp.safetensors", "mean_out"),
    "turbo": ("loras", "minimax_h3_turbo_4step_ema_ckpt500.safetensors", "blocks.0.adaln_proj.linear.lora_A.weight"),
}
EXTRAS = ("nodes_minimax_h3", "nodes_custom_sampler", "nodes_video", "nodes_audio")
CUSTOM = ("ComfyUI-ClipProj", "ComfyUI-MiniMax-H3-Turbo")
SIGNATURES = {
    "dit": [1025, 8], "video": [1, 1, 2048], "audio": [32],
    "encoder": [2560, 2048], "projection": [5120], "turbo": [16, 2688],
    "time_grid": [1025, 2688],
}


def reserve_gib():
    size = float(os.environ.get("TV_ANIME_RESERVE_GIB", "4.5"))
    if not 1 <= size <= 12:
        raise ValueError("TV_ANIME_RESERVE_GIB must be between 1 and 12")
    return size


def _check_header(path, role):
    with path.open("rb") as src:
        size = int.from_bytes(src.read(8), "little")
        if not 0 < size <= 64 * 1024**2:
            raise ValueError("invalid safetensors header length")
        tensors = json.loads(src.read(size))
    meta = tensors.pop("__metadata__", {})
    key = "silu_t_emb_grid" if role == "time_grid" else MODELS[role][2]
    if key not in tensors or tensors[key]["shape"] != SIGNATURES[role]:
        raise ValueError("model signature mismatch")
    cursor = 0
    for start, stop in sorted(t["data_offsets"] for t in tensors.values()):
        if cursor != start or start > stop:
            raise ValueError("invalid tensor offsets")
        cursor = stop
    if cursor + 8 + size != path.stat().st_size:
        raise ValueError("truncated or oversized checkpoint")
    if role == "dit":
        layers = json.loads(meta["_quantization_metadata"])["layers"]
        q = layers["blocks.0.attn.qkv_proj"]
        if q["format"] != "asym_w4a8_int8" or not q["convrot"]:
            raise ValueError("expected W4A8 ConvRot")


def doctor():
    """Fast static preflight. validate_local() additionally runs Comfy's own validator."""
    root = Path(os.environ.get("TV_ANIME_COMFY_DIR", COMFY)).resolve()
    python = Path(os.environ.get("TV_ANIME_COMFY_PYTHON", root.parent / "python/python.exe")).resolve()
    errors, models = [], {}
    for path in (python, root / "nodes.py", root / "execution.py",
                 *(root / "comfy_extras" / (name + ".py") for name in EXTRAS),
                 *(root / "custom_nodes" / name / "__init__.py" for name in CUSTOM)):
        if not path.is_file():
            errors.append(f"missing {path}")
    paths = {k: root / "models" / row[0] / row[1] for k, row in MODELS.items()}
    paths["time_grid"] = root / "custom_nodes/ComfyUI-MiniMax-H3-Turbo/h3_silu_temb_grid.safetensors"
    for key, path in paths.items():
        models[key] = path.name
        try:
            _check_header(path, key)
        except (ValueError, OSError, KeyError, TypeError, AttributeError) as exc:
            errors.append(f"{key}: {path.name} {exc}")
    return dict(ok=not errors, errors=errors, models=models, comfy=str(root), reserve_gib=reserve_gib(),
                python=str(python), mode="FL2VA", check="files_and_headers_only")


def aligned_frames(frames):
    if type(frames) is not int or not 5 <= frames <= 362:
        raise ValueError("H3 frame count must be an integer in [5,362]")
    return frames + (5 - frames) % 17


def _node(kind, **kwargs):
    return {"class_type": kind, "inputs": kwargs}


def build_graph(*, first, prompt, last=None, width=864, height=480, frames=124, seed=1):
    """API-format graph for the installed 16 GiB FL2VA profile, including audio."""
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("empty H3 prompt")
    if any(type(n) is not int or not 32 <= n <= 4096 or n % 32 for n in (width, height)):
        raise ValueError("H3 width and height must be multiples of 32 in [32,4096]")
    if type(seed) is not int or not 0 <= seed < 2**64:
        raise ValueError("H3 requires an unsigned 64-bit seed")
    for f in [first] + ([last] if last is not None else []):
        if not isinstance(f, str) or not f.strip() or Path(f).name != f or '\\' in f or ':' in f or f == '..':
            raise ValueError("graph expects a plain local input filename")
    weights = {k: row[1] for k, row in MODELS.items()}
    graph = {
        "1": _node("UNETLoader", unet_name=weights["dit"], weight_dtype="default"),
        "2": _node("ClipProjLoader", clip_name=weights["encoder"], type="auto",
                   projection=weights["projection"], device="cuda:0", mode="streaming"),
        "3": _node("VAELoader", vae_name=weights["video"]),
        "4": _node("VAELoader", vae_name=weights["audio"]),
        "5": _node("LoadImage", image=first),
        "7": _node("MiniMaxH3ImageToVideo", clip=["2", 0], vae=["3", 0], prompt=prompt,
                   width=width, height=height, length=aligned_frames(frames), first_frame=["5", 0]),
        "8": _node("MiniMaxH3TurboLoRA", model=["1", 0], lora_name=weights["turbo"],
                   strength=1.0, low_vram=True),
        "9": _node("MiniMaxH3SigmaShift", model=["8", 0], shift_video=12.0, shift_audio=3.0),
        "10": _node("BasicGuider", model=["9", 0], conditioning=["7", 0]),
        "11": _node("BasicScheduler", scheduler="simple", steps=6, denoise=1.0, model=["9", 0]),
        "12": _node("RandomNoise", noise_seed=seed),
        "13": _node("MiniMaxH3TurboSampler"),
        "14": _node("SamplerCustomAdvanced", noise=["12", 0], guider=["10", 0],
                    sampler=["13", 0], sigmas=["11", 0], latent_image=["7", 1]),
        "15": _node("VAEDecode", samples=["14", 0], vae=["3", 0]),
        "16": _node("VAEDecodeAudio", samples=["14", 0], vae=["4", 0]),
        "17": _node("CreateVideo", images=["15", 0], audio=["16", 0], fps=24.0),
        "18": _node("SaveVideo", video=["17", 0], filename_prefix="take",
                    format="mp4", **{"format.codec": "h264"}),
    }
    if last is not None:
        graph["6"] = _node("LoadImage", image=last)
        graph["7"]["inputs"]["last_frame"] = ["6", 0]
    return graph


async def _worker(work, check):
    # Imports must happen inside the bundled interpreter, after chdir to Comfy.
    root = Path.cwd()
    sys.path.insert(0, str(root))
    import torch
    from comfy.cli_args import args
    args.disable_dynamic_vram = args.disable_pinned_memory = args.disable_metadata = True
    # PyTorch 2.7/cu128 has no compiled comfy-kitchen CUDA path on this machine.
    # The eager W4A8 path expands a full layer to float and exceeds 16 GiB.
    args.enable_triton_backend = True
    args.disable_triton_backend = False
    args.reserve_vram = reserve_gib()
    import nodes
    import comfy_kitchen as kitchen
    triton = kitchen.list_backends().get("triton", {})
    if not triton.get("available") or triton.get("disabled"):
        raise RuntimeError("H3 16 GiB profile requires an active comfy-kitchen Triton backend")
    import folder_paths
    import execution
    if not torch.cuda.is_available() or not Path(nodes.__file__).samefile(root / "nodes.py"):
        raise RuntimeError("TV Anime requires CUDA and the configured ComfyUI nodes")
    folder_paths.set_input_directory(str(work))
    folder_paths.set_output_directory(str(work))
    folder_paths.set_temp_directory(str(work))
    for name in EXTRAS:
        if not await nodes.load_custom_node(str(root / "comfy_extras" / (name + ".py")),
                                            module_parent="comfy_extras"):
            raise RuntimeError(f"failed to load {name}")
    for name in CUSTOM:
        if not await nodes.load_custom_node(str(root / "custom_nodes" / name)):
            raise RuntimeError(f"failed to load {name}")
    for folder, name, _ in MODELS.values():
        actual = folder_paths.get_full_path_or_raise(folder, name)
        if not (root / "models" / folder / name).samefile(actual):
            raise RuntimeError(f"model search path mismatch: {actual}")
    from PIL import Image, ImageOps
    job = json.loads((work / "job.json").read_text(encoding="utf8"))
    if check:
        for name in ("first.png", "last.png"):
            with (work / name).open("xb") as image_file:
                Image.new("RGB", (64, 64)).save(image_file, format="PNG")
    graph = build_graph(**job)
    for key in ("first", "last"):
        if job.get(key):
            with Image.open(work / job[key]) as image:
                if getattr(image, "n_frames", 1) != 1:
                    raise ValueError("use one still per keyframe")
                img = ImageOps.exif_transpose(image)
                if not check and abs(img.width / img.height / (job["width"] / job["height"]) - 1) > .03:
                    raise ValueError(f"{key} does not match H3 canvas aspect ratio")
    variants = [graph, build_graph(**dict(job, last=None))] if check else [graph]
    for variant in variants:
        valid, error, outputs, details = await execution.validate_prompt("tv-anime", variant, None)
        if not valid:
            raise RuntimeError(f"{error}: {details}")
    if check:
        return
    server = SimpleNamespace(client_id=None, sockets_metadata={}, send_sync=lambda *a: None)
    runner = execution.PromptExecutor(server, execution.CacheType.NONE,
                                      cache_args={"ram": 0, "ram_inactive": 0})
    await runner.execute_async(graph, "tv-anime", execute_outputs=outputs)
    if not runner.success:
        raise RuntimeError(str(runner.status_messages[-1])[:1600])


def _launch(state, work, job, check):
    if not state["ok"]:
        raise RuntimeError("\n".join(state["errors"]))
    (work / "job.json").write_text(json.dumps(job, ensure_ascii=False), encoding="utf8")
    command = [state["python"], "-B", "-u", "-X", "utf8", str(Path(__file__).resolve()),
               "check" if check else "render", str(work)]
    env = dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    with subprocess.Popen(command, cwd=state["comfy"], env=env, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf8",
                          errors="replace") as worker:
        tail = ""
        try:
            for line in worker.stdout:
                tail = (tail + line)[-5000:]
                if not check and ("it/s" in line or "s/it" in line):
                    print(line.strip(), file=sys.stderr, flush=True)
            if worker.wait():
                raise RuntimeError(f"H3 worker exited {worker.returncode}: {tail}")
        except KeyboardInterrupt:
            worker.terminate()
            raise


def validate_local():
    """Check the actual Comfy graph without loading a model or sampling."""
    state = doctor()
    with tempfile.TemporaryDirectory(prefix="tv-anime-check-") as tmp:
        _launch(state, Path(tmp), dict(first="first.png", last="last.png", prompt="check"), True)
    return dict(state, check="comfy_validate_prompt_no_sampling")


def render(*, first, prompt, output, last=None, width=864, height=480, frames=124, seed=1):
    start = time.monotonic()
    output = Path(output)
    if output.suffix.lower() != ".mp4" or output.exists():
        raise ValueError("H3 requires a new .mp4 output")
    job = dict(first="first.png", last="last.png" if last is not None else None, prompt=prompt,
               width=width, height=height, frames=frames, seed=seed)
    graph = build_graph(**job)
    with tempfile.TemporaryDirectory(prefix="tv-anime-h3-") as tmp:
        work = Path(tmp)
        shutil.copyfile(first, work / job["first"])
        if last is not None:
            shutil.copyfile(last, work / job["last"])
        _launch(doctor(), work, job, False)
        movies = list(work.glob("take_*.mp4"))
        if len(movies) != 1 or not movies[0].stat().st_size:
            raise RuntimeError("H3 worker did not return one video")
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("xb") as dest, movies[0].open("rb") as src:
            shutil.copyfileobj(src, dest)
    return dict(output=output.name, fps=24, frames=aligned_frames(frames), seed=seed, reserve_gib=reserve_gib(),
                elapsed_seconds=round(time.monotonic()-start, 2), graph=graph, mode="FL2VA")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(json.dumps(validate_local(), ensure_ascii=False, indent=2))
    elif len(sys.argv) == 3 and sys.argv[1] in ("check", "render"):
        asyncio.run(_worker(Path(sys.argv[2]), sys.argv[1] == "check"))
    else:
        raise SystemExit("Run without arguments to validate the local H3 graph.")
