"""Local ComfyUI H3 FL2VA / Ref2VA, one isolated worker per take, no HTTP or GUI."""
from __future__ import annotations

import asyncio
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import re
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
REF_DIT = "minimax_h3_ref2va_pruned_w6a8.safetensors"
REF_ENCODER = "qwen3vl_32b_minimax_h3_int8_convrot.safetensors"
# Comfy-Org/MiniMax-H3 SHA256 fields, not Xet hashes. See references/h3-backend.md.
REF_DIGESTS = {
    "minimax_h3_ref2va_pruned_int8_convrot.safetensors":
        "9255f52b6677845ad238f20dfaafa94727053694127ab7f255c048f0f9365779",
    REF_DIT: "ece96bbbce76670ec782de84acc888fd9d9b210bd2ab97c1957b39896734f9f1",
}
SIGNATURES = {
    "dit": [1025, 8], "video": [1, 1, 2048], "audio": [32],
    "encoder": [2560, 2048], "projection": [5120], "turbo": [16, 2688],
    "time_grid": [1025, 2688], "ref_dit": [5376, 96], "ref_encoder": [151936, 5120],
}
FL_CANVAS = (1344, 768)
LEGACY_CANVAS = (864, 480)


def profile(mode="FL2VA", sampler=None, steps=None):
    if mode not in ("FL2VA", "Ref2VA"):
        raise ValueError("H3 mode must be FL2VA or Ref2VA")
    if sampler is None:
        # Steps alone used to select an FL2VA preview. Keep those calls reproducible.
        sampler = "turbo" if mode == "FL2VA" and steps in (6, 8) else "standard"
    if sampler not in ("turbo", "standard") or (mode == "Ref2VA" and sampler != "standard"):
        raise ValueError(f"{mode} unsupported sampler {sampler!r}. Ref2VA requires standard.")
    choices = (6, 8) if sampler == "turbo" else (20,)
    if steps is None:
        steps = choices[0]
    if type(steps) is not int or steps not in choices:
        raise ValueError(f"H3 {sampler} steps must be one of {choices}")
    return dict(mode=mode, sampler=sampler, steps=steps)


def _dimensions(config, width, height):
    """The C canvas belongs to FL2VA standard, never to the reference pipeline."""
    canvas = FL_CANVAS if config["mode"] == "FL2VA" and config["sampler"] == "standard" else LEGACY_CANVAS
    return (width if width is not None else canvas[0], height if height is not None else canvas[1])


def _ref_encoder():
    name = os.environ.get("TV_ANIME_REF_ENCODER", "clipproj4b")
    if name not in ("native32b", "clipproj4b"):
        raise ValueError("TV_ANIME_REF_ENCODER must be native32b or clipproj4b")
    return name


def _models(config):
    if config["mode"] == "Ref2VA":
        name = Path(os.environ.get("TV_ANIME_REF_DIT", REF_DIT))
        if (name.anchor or ".." in name.parts or ":" in str(name)
                or "ref2va" not in name.name.lower() or "fl2va" in name.name.lower()
                or name.suffix.lower() != ".safetensors"):
            raise ValueError("TV_ANIME_REF_DIT must name a Ref2VA .safetensors under diffusion_models")
        models = {"ref_dit": ("diffusion_models", str(name), "video_patch_proj.weight"),
                  "video": MODELS["video"], "audio": MODELS["audio"]}
        if _ref_encoder() == "native32b":
            models["ref_encoder"] = ("text_encoders", REF_ENCODER, "model.embed_tokens.weight")
        else:
            models.update(encoder=MODELS["encoder"], projection=MODELS["projection"])
        return models
    return {k: v for k, v in MODELS.items() if k != "turbo" or config["sampler"] == "turbo"}


def _extensions(config):
    if config["mode"] == "Ref2VA" and _ref_encoder() == "native32b":
        return ()
    return ("ComfyUI-ClipProj",) + (("ComfyUI-MiniMax-H3-Turbo",) if config["sampler"] == "turbo" else ())


def _read_only_ref(mode):
    if mode != "Ref2VA":
        return False
    value = os.environ.get("TV_ANIME_REF_MMAP", "1" if os.name == "nt" else "0")
    if value not in ("0", "1"):
        raise ValueError("TV_ANIME_REF_MMAP must be 0 or 1")
    return value == "1"


def _read_only_fl(config):
    if config["mode"] != "FL2VA" or config["sampler"] != "standard":
        return False
    value = os.environ.get("TV_ANIME_FL_MMAP", "1" if os.name == "nt" else "0")
    if value not in ("0", "1"):
        raise ValueError("TV_ANIME_FL_MMAP must be 0 or 1")
    return value == "1"


def _ref_identity(state):
    """FL2VA and Ref2VA have matching tensor dimensions. Check the actual file at launch."""
    if state.get("mode") != "Ref2VA":
        return {}
    path = Path(state["comfy"]) / "models/diffusion_models" / state["models"]["ref_dit"]
    known = REF_DIGESTS.get(path.name.lower())
    expected = known or os.environ.get("TV_ANIME_REF_SHA256", "").lower()
    if not re.fullmatch("[0-9a-f]{64}", expected):
        raise ValueError("Unknown Ref2VA build. Set TV_ANIME_REF_SHA256 to its publisher's SHA256.")
    digest = hashlib.sha256()
    with path.open("rb") as src:
        for block in iter(lambda: src.read(4 * 1024 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != expected:
        raise ValueError(f"Ref2VA checkpoint SHA256 mismatch: {path.name}")
    return {"ref_dit_sha256": expected}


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
    keys = {"time_grid": "silu_t_emb_grid", "ref_dit": "video_patch_proj.weight",
            "ref_encoder": "model.embed_tokens.weight"}
    key = keys[role] if role in keys else MODELS[role][2]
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
    if role == "ref_encoder" and "minimax_h3_te" not in meta:
        raise ValueError("expected MiniMax H3 Qwen3-VL encoder")
    if role == "ref_dit":
        for key, shape in {"audio_patch_proj.weight": [5376, 32], "condition_proj.weight": [5376, 5120],
                           "final_layer.audio_out.weight": [32, 5376]}.items():
            if tensors.get(key, {}).get("shape") != shape:
                raise ValueError(f"expected MiniMax H3 audiovisual base, mismatch at {key}")
        # The official W6A8 output head stores 3 bytes per 4 channels.
        head = tensors.get("final_layer.video_out.weight", {}).get("shape")
        if head not in ([96, 5376], [96, 4032], [96, 2688]):
            raise ValueError("expected MiniMax H3 video output head")
        if "fl2va" in str(meta).lower():
            raise ValueError("unexpected FL2VA metadata on Ref2VA checkpoint")


def doctor(*, mode="FL2VA", sampler=None, steps=None):
    """Fast static preflight. validate_local() additionally runs Comfy's own validator."""
    root = Path(os.environ.get("TV_ANIME_COMFY_DIR", COMFY)).resolve()
    python = Path(os.environ.get("TV_ANIME_COMFY_PYTHON", root.parent / "python/python.exe")).resolve()
    config = profile(mode, sampler, steps)
    errors, models = [], {}
    for path in (python, root / "nodes.py", root / "execution.py",
                 *(root / "comfy_extras" / (name + ".py") for name in EXTRAS),
                 *(root / "custom_nodes" / name / "__init__.py" for name in _extensions(config))):
        if not path.is_file():
            errors.append(f"missing {path}")
    paths = {k: root / "models" / row[0] / row[1] for k, row in _models(config).items()}
    if "turbo" in paths:
        paths["time_grid"] = root / "custom_nodes/ComfyUI-MiniMax-H3-Turbo/h3_silu_temb_grid.safetensors"
    for key, path in paths.items():
        models[key] = str(path.relative_to(root / "models/diffusion_models")) if key == "ref_dit" else path.name
        try:
            if key == "ref_dit":
                path.resolve().relative_to((root / "models/diffusion_models").resolve())
                fl = root / "models" / MODELS["dit"][0] / MODELS["dit"][1]
                if fl.exists() and path.exists() and fl.samefile(path):
                    raise ValueError("Ref2VA cannot use the FL2VA checkpoint")
            _check_header(path, key)
        except (ValueError, OSError, KeyError, TypeError, AttributeError) as exc:
            errors.append(f"{key}: {path.name} {exc}")
    return dict(ok=not errors, errors=errors, models=models, comfy=str(root), reserve_gib=reserve_gib(),
                ref_mmap=_read_only_ref(mode), fl_mmap=_read_only_fl(config),
                default_canvas=list(_dimensions(config, None, None)),
                python=str(python), **config, check="files_and_headers_only")


def aligned_frames(frames):
    if type(frames) is not int or not 5 <= frames <= 362:
        raise ValueError("H3 frame count must be an integer in [5,362]")
    return frames + (5 - frames) % 17


def _node(kind, **kwargs):
    return {"class_type": kind, "inputs": kwargs}


def _refs(mode, first, last, ref_images, ref_videos, ref_audios, prompt):
    groups = []
    for label, group, limit in (("Picture", ref_images, 9), ("Video", ref_videos, 3),
                                ("Audio", ref_audios, 3)):
        if group is None:
            group = []
        if not isinstance(group, (list, tuple)) or len(group) > limit:
            raise ValueError(f"{label} references must be a list of at most {limit}")
        groups.append(group)
    count = sum(map(len, groups))
    if mode == "FL2VA":
        if first is None or count:
            raise ValueError("FL2VA needs first, optionally last, and no Ref2VA inputs")
    else:
        if first is not None or last is not None or not 1 <= count <= 12:
            raise ValueError("Ref2VA needs 1–12 references and cannot accept first or last")
        expected = {f"<{label} {n+1}>" for label, group in zip(("Picture", "Video", "Audio"), groups)
                    for n in range(len(group))}
        actual = set(re.findall(r"<(?:Picture|Video|Audio)\b[^>]*>", prompt, re.I))
        if actual != expected:
            raise ValueError(f"Ref2VA prompt must use these references: {sorted(expected)}")
    return groups


def _reference_nodes(graph, groups):
    # Autogrow sockets count from zero, while H3 text ordinals count from one.
    inputs = graph["7"]["inputs"]
    i = 20
    for name, group in zip(("image", "video", "audio"), groups):
        for n, filename in enumerate(group):
            if name == "image":
                graph[str(i)] = _node("LoadImage", image=filename)
            elif name == "audio":
                graph[str(i)] = _node("LoadAudio", audio=filename)
            else:
                graph[str(i)] = _node("LoadVideo", file=filename)
                i += 1
                graph[str(i)] = _node("GetVideoComponents", video=[str(i-1), 0])
            inputs[f"ref_{name}s.ref_{name}_{n}"] = [str(i), 0]
            i += 1
    return i  # first unoccupied ID after all references and video splitters


def _guides(mode, frames, guides):
    """Ref2VA has no dedicated endpoints. FL2VA reserves both for first/last."""
    if guides is None:
        return []
    if not isinstance(guides, list) or mode not in ("FL2VA", "Ref2VA"):
        raise ValueError("guides must be a list of FL2VA or Ref2VA keyframes")
    aligned_frames(frames)
    # Do not place a guide in padding, even if Comfy would accept the index.
    first, last = (0, frames - 1) if mode == "Ref2VA" else (1, frames - 2)
    previous = first - 1
    result = []
    for guide in guides:
        if not isinstance(guide, dict) or set(guide) != {"frame", "file"}:
            raise ValueError("each guide requires exactly frame and file")
        frame, file = guide["frame"], guide["file"]
        if type(frame) is not int or not previous < frame <= last:
            raise ValueError(f"guide frames must strictly increase within {first}..{last}")
        if not isinstance(file, (str, Path)) or not str(file).strip() or not Path(file).name.strip():
            raise ValueError("guide file must be an image path")
        path = Path(file)
        if ".." in path.parts or ":" in path.name or "\\" in path.name:
            raise ValueError("invalid guide file path")
        result.append((frame, path))
        previous = frame
    return result


def build_graph(*, first=None, prompt, last=None, width=None, height=None, frames=124, seed=1,
                mode="FL2VA", sampler=None, steps=None, ref_images=None, ref_videos=None, ref_audios=None,
                guides=None):
    """Build an API graph without requiring installed model files. doctor verifies them."""
    config = profile(mode, sampler, steps)
    width, height = _dimensions(config, width, height)
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("empty H3 prompt")
    if any(type(n) is not int or not 32 <= n <= 4096 or n % 32 for n in (width, height)):
        raise ValueError("H3 width and height must be multiples of 32 in [32,4096]")
    if type(seed) is not int or not 0 <= seed < 2**64:
        raise ValueError("H3 requires an unsigned 64-bit seed")
    groups = _refs(mode, first, last, ref_images, ref_videos, ref_audios, prompt)
    anchors = _guides(mode, frames, guides)
    files = [f for f in (first, last) if f is not None] + [f for group in groups for f in group]
    for f in files:
        if not isinstance(f, str) or not f.strip() or Path(f).name != f or '\\' in f or ':' in f or f == '..':
            raise ValueError("graph expects a plain local input filename")
    weights = {k: row[1] for k, row in _models(config).items()}
    turbo = config["sampler"] == "turbo"
    model = ["9", 0] if turbo else ["1", 0]
    cond = dict(clip=["2", 0], vae=["3", 0], prompt=prompt,
                width=width, height=height, length=aligned_frames(frames))
    graph = {
        "1": _node("UNETLoader", unet_name=weights["dit" if mode == "FL2VA" else "ref_dit"], weight_dtype="default"),
        "3": _node("VAELoader", vae_name=weights["video"]),
        "4": _node("VAELoader", vae_name=weights["audio"]),
        "10": _node("BasicGuider", model=model, conditioning=["7", 0]),
        "11": _node("BasicScheduler", scheduler="simple", steps=config["steps"], denoise=1.0, model=model),
        "12": _node("RandomNoise", noise_seed=seed),
        "13": _node("MiniMaxH3TurboSampler") if turbo else _node("KSamplerSelect", sampler_name="res_multistep"),
        "14": _node("SamplerCustomAdvanced", noise=["12", 0], guider=["10", 0],
                    sampler=["13", 0], sigmas=["11", 0], latent_image=["7", 1]),
        "15": _node("VAEDecode", samples=["14", 0], vae=["3", 0]),
        "16": _node("VAEDecodeAudio", samples=["14", 0], vae=["4", 0]),
        "17": _node("CreateVideo", images=["15", 0], audio=["16", 0], fps=24.0),
        "18": _node("SaveVideo", video=["17", 0], filename_prefix="take",
                    format="mp4", **{"format.codec": "h264"}),
    }
    if turbo:
        graph["8"] = _node("MiniMaxH3TurboLoRA", model=["1", 0], lora_name=weights["turbo"],
                           strength=1.0, low_vram=True)
        graph["9"] = _node("MiniMaxH3SigmaShift", model=["8", 0], shift_video=12.0, shift_audio=3.0)
    if "ref_encoder" in weights:
        graph["2"] = _node("CLIPLoader", clip_name=weights["ref_encoder"], type="minimax", device="default")
    else:
        graph["2"] = _node("ClipProjLoader", clip_name=weights["encoder"], type="auto",
                           projection=weights["projection"], device="cuda:0", mode="streaming")
    if mode == "FL2VA":
        graph["5"] = _node("LoadImage", image=first)
        graph["7"] = _node("MiniMaxH3ImageToVideo", **cond, first_frame=["5", 0])
        if last is not None:
            graph["6"] = _node("LoadImage", image=last)
            graph["7"]["inputs"]["last_frame"] = ["6", 0]
        next_id = 20
    else:
        graph["7"] = _node("MiniMaxH3ReferenceToVideo", **cond, audio_vae=["4", 0], ref_image_size="match")
        next_id = _reference_nodes(graph, groups)
    # AddGuide extends conditioning with VAE keyframes on the *target* timeline.
    # Only inputs on node 7 are visible to Qwen, including the numbered references.
    positive = ["7", 0]
    for frame, path in anchors:
        image_id, guide_id = str(next_id), str(next_id + 1)
        graph[image_id] = _node("LoadImage", image=path.name)
        graph[guide_id] = _node("MiniMaxH3AddGuide", positive=positive, vae=["3", 0],
                                latent=["7", 1], image=[image_id, 0], frame_idx=frame)
        positive = [guide_id, 0]
        next_id += 2
    graph["10"]["inputs"]["conditioning"] = positive
    return graph


def _install_dit_loader(nodes, folder_paths, name):
    """In the one-shot worker, keep the UNETLoader interface and change only DiT I/O."""
    import comfy.sd
    import comfy.storage
    import comfy.utils
    from comfy_aimdo import model_mmap
    if model_mmap.lib is None or not callable(getattr(comfy.utils, "load_safetensors", None)):
        raise RuntimeError("Read-only model mapping unavailable. Check TV_ANIME_FL_MMAP or TV_ANIME_REF_MMAP.")

    class MappedLoader(nodes.UNETLoader):
        def load_unet(self, unet_name, weight_dtype):
            if unet_name != name or weight_dtype != "default":
                raise ValueError("unexpected H3 DiT request")
            path = folder_paths.get_full_path_or_raise("diffusion_models", unet_name)
            tensors, metadata = comfy.utils.load_safetensors(path)
            comfy.storage.annotate_state_dict(tensors, path)
            model = comfy.sd.load_diffusion_model_state_dict(tensors, metadata=metadata, disable_dynamic=True)
            if model is None:
                raise RuntimeError(f"unsupported H3 model: {unet_name}")
            return (model,)

    nodes.NODE_CLASS_MAPPINGS["UNETLoader"] = MappedLoader


async def _worker(work, check):
    # Imports must happen inside the bundled interpreter, after chdir to Comfy.
    root = Path.cwd()
    job = json.loads((work / "job.json").read_text(encoding="utf8"))
    config = profile(**{k: job[k] for k in ("mode", "sampler", "steps") if k in job})
    inputs_only = check and job.pop("inputs_only", False)
    sys.path.insert(0, str(root))
    import torch
    from comfy.cli_args import args
    args.disable_dynamic_vram = args.disable_pinned_memory = args.disable_metadata = True
    # PyTorch 2.7/cu128 has no compiled comfy-kitchen CUDA path on this machine.
    # The eager W4A8 path expands a full layer to float and exceeds 16 GiB.
    args.enable_triton_backend = True
    args.disable_triton_backend = False
    args.reserve_vram = reserve_gib()
    # Loading the mapping library alone does not enable DynamicVRAM or initialize its devices.
    read_only = (_read_only_ref(config["mode"]) or _read_only_fl(config)) and not inputs_only
    if read_only:
        from comfy_aimdo import control
        if not control.init():
            raise RuntimeError("cannot load the ComfyUI model mapping library")
    import nodes
    import comfy_kitchen as kitchen
    triton = kitchen.list_backends().get("triton", {})
    if not triton.get("available") or triton.get("disabled"):
        raise RuntimeError("H3 16 GiB profile requires an active comfy-kitchen Triton backend")
    import folder_paths
    import execution
    if read_only:
        role = "ref_dit" if config["mode"] == "Ref2VA" else "dit"
        _install_dit_loader(nodes, folder_paths, _models(config)[role][1])
    if not torch.cuda.is_available() or not Path(nodes.__file__).samefile(root / "nodes.py"):
        raise RuntimeError("TV Anime requires CUDA and the configured ComfyUI nodes")
    folder_paths.set_input_directory(str(work))
    folder_paths.set_output_directory(str(work))
    folder_paths.set_temp_directory(str(work))
    for name in EXTRAS:
        if not await nodes.load_custom_node(str(root / "comfy_extras" / (name + ".py")),
                                            module_parent="comfy_extras"):
            raise RuntimeError(f"failed to load {name}")
    for name in _extensions(config):
        if not await nodes.load_custom_node(str(root / "custom_nodes" / name)):
            raise RuntimeError(f"failed to load {name}")
    for role, (folder, name, _) in _models(config).items():
        if inputs_only and role == "ref_dit":
            continue
        actual = folder_paths.get_full_path_or_raise(folder, name)
        if not (root / "models" / folder / name).samefile(actual):
            raise RuntimeError(f"model search path mismatch: {actual}")
    from PIL import Image, ImageOps
    guide_files = [g["file"] for g in job.get("guides", [])]
    if check:
        for name in ("first.png", "last.png", *guide_files):
            with (work / name).open("xb") as image_file:
                Image.new("RGB", (64, 64)).save(image_file, format="PNG")
    graph = build_graph(**job)
    for name in [job.get("first"), job.get("last"), *guide_files, *job.get("ref_images", [])]:
        if not name:
            continue
        with Image.open(work / name) as image:
            if getattr(image, "n_frames", 1) != 1:
                raise ValueError("use one still per keyframe or image reference")
            img = ImageOps.exif_transpose(image)
            on_canvas = config["mode"] == "FL2VA" or name in guide_files
            if not check and on_canvas and abs(img.width / img.height / (job["width"] / job["height"]) - 1) > .03:
                raise ValueError(f"{name} does not match H3 canvas aspect ratio")
    variants = [graph]
    if check:
        variants.append(build_graph(**dict(job, guides=[])))
        if config["mode"] == "FL2VA":
            variants.append(build_graph(**dict(job, last=None, guides=[])))
    for variant in variants:
        if inputs_only:
            validated = {}
            end = variant["10"]["inputs"]["conditioning"][0]
            valid, reasons, _ = await execution.validate_inputs("tv-anime", variant, end, validated)
            expected = {"2", "3", "4", "7"} | {k for k in variant if int(k) >= 20}
            if not valid or not expected.issubset(validated):
                raise RuntimeError(f"Ref2VA conditioning failed: {reasons}, {validated}")
            continue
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


def _check_job(work, config, inputs_only=False):
    if config["mode"] == "FL2VA":
        return dict(first="first.png", last="last.png", prompt="check",
                    guides=[dict(frame=16, file="guide-16.png"), dict(frame=32, file="guide-32.png")],
                    **config)
    # Real files exercise Comfy's upload widgets. They stay inside the temporary directory.
    for pattern, name in (("color=s=64x64:r=24:d=2", "clip.mp4"),
                          ("anullsrc=r=32000:cl=stereo:d=2", "sound.wav")):
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i", pattern,
                        str(work / name)], check=True)
    return dict(**config, inputs_only=inputs_only, ref_images=["first.png", "last.png"],
                ref_videos=["clip.mp4"], ref_audios=["sound.wav"],
                guides=[dict(frame=n, file=f"guide-{n}.png") for n in (0, 60, 123)],
                prompt="<Picture 1> <Picture 2> <Video 1> <Audio 1>")


def validate_ref_nodes():
    """Validate the reference input branch alone, explicitly without testing a DiT."""
    config = profile("Ref2VA")
    state = doctor(**config)
    errors = [s for s in state["errors"] if not s.startswith("ref_dit:")]
    with tempfile.TemporaryDirectory(prefix="tv-anime-ref-check-") as tmp:
        work = Path(tmp)
        _launch(dict(state, ok=not errors, errors=errors), work, _check_job(work, config, True), True)
    return dict(state, ok=False, input_nodes_ok=True, check="conditioning_only_no_dit_no_sampling")


def validate_local(*, mode="FL2VA", sampler=None, steps=None):
    """Check the actual Comfy graph without loading a model or sampling."""
    config = profile(mode, sampler, steps)
    state = doctor(**config)
    if not state["ok"]:
        raise RuntimeError("\n".join(state["errors"]))
    identity = _ref_identity(state)
    with tempfile.TemporaryDirectory(prefix="tv-anime-check-") as tmp:
        work = Path(tmp)
        _launch(state, work, _check_job(work, config), True)
    return dict(state, **identity, check="comfy_validate_prompt_no_sampling")


def check_media(ref_videos, ref_audios, frames):
    """Comfy receives reference video at 24 fps and discards its embedded audio."""
    result = {}
    for kind, files in (("video", ref_videos), ("audio", ref_audios)):
        total = Fraction(0)
        for n, path in enumerate(files, start=1):
            path = Path(path).resolve(strict=True)
            count = ["-count_frames"] if kind == "video" else []
            raw = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", kind[0]+":0",
                                           *count, "-show_streams", "-of", "json", str(path)])
            streams = json.loads(raw)["streams"]
            if not streams:
                raise ValueError(f"{path}: missing {kind} stream")
            stream = streams[0]
            try:
                duration = Fraction(stream["duration"])
                if kind == "video" and (Fraction(stream["avg_frame_rate"]) != 24
                                       or Fraction(stream["r_frame_rate"]) != 24):
                    raise ValueError("expected 24 fps")
            except (ValueError, KeyError, ZeroDivisionError) as exc:
                raise ValueError(f"{path}: check duration and reference video 24 fps") from exc
            total += duration
            if not 2 <= duration <= 15 or total > 15:
                raise ValueError(f"{kind} references must each be 2–15 s and total at most 15 s")
            info = {"seconds": float(duration)}
            if kind == "video":
                # MiniMaxH3ReferenceToVideo truncates the decoded sequence first
                # to the output length, then DOWN to the nearest 17k+5 boundary.
                try:
                    source = int(stream["nb_read_frames"])
                except (KeyError, TypeError, ValueError) as exc:
                    raise ValueError(f"{path}: no decoded frame count") from exc
                if source < 5:
                    raise ValueError(f"{path}: MiniMax H3 needs at least 5 decoded frames")
                limit = min(source, aligned_frames(frames))
                used = limit - (limit - 5) % 17
                info.update(source_frames=source, used_frames=used, dropped_frames=source - used, soundtrack=False)
                if used != source:
                    info["warning"] = f"Ref2VA keeps frames [0,{used}) of {source}. Check the final pose."
            result[f"{kind}_{n}"] = info
    return result


def render(*, first=None, prompt, output, last=None, width=None, height=None, frames=124, seed=1,
           mode="FL2VA", sampler=None, steps=None, ref_images=None, ref_videos=None, ref_audios=None,
           guides=None):
    start = time.monotonic()
    output = Path(output)
    if output.suffix.lower() != ".mp4" or output.exists():
        raise ValueError("H3 requires a new .mp4 output")
    config = profile(mode, sampler, steps)
    width, height = _dimensions(config, width, height)
    groups = _refs(mode, first, last, ref_images, ref_videos, ref_audios, prompt)
    job = dict(first="first.png" if first is not None else None, last="last.png" if last is not None else None,
               prompt=prompt, width=width, height=height, frames=frames, seed=seed, **config)
    inputs = {job[k]: path for k, path in (("first", first), ("last", last)) if path is not None}
    for frame, path in _guides(mode, frames, guides):
        name = f"guide-{frame}{path.suffix.lower()}"
        inputs[name] = path
        job.setdefault("guides", []).append(dict(frame=frame, file=name))
    for key, group in zip(("ref_images", "ref_videos", "ref_audios"), groups):
        names = [f"{key}_{n}{Path(p).suffix.lower()}" for n, p in enumerate(group, start=1)]
        inputs.update(zip(names, group))
        job[key] = names
    graph = build_graph(**job)
    state = doctor(**config)
    if not state["ok"]:
        raise RuntimeError("\n".join(state["errors"]))
    with tempfile.TemporaryDirectory(prefix="tv-anime-h3-") as tmp:
        work = Path(tmp)
        for name, path in inputs.items():
            shutil.copyfile(path, work / name)
        media = check_media([work / f for f in job["ref_videos"]], [work / f for f in job["ref_audios"]], frames)
        identity = _ref_identity(state)
        _launch(state, work, job, False)
        movies = list(work.glob("take_*.mp4"))
        if len(movies) != 1 or not movies[0].stat().st_size:
            raise RuntimeError("H3 worker did not return one video")
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("xb") as dest, movies[0].open("rb") as src:
            shutil.copyfileobj(src, dest)
    return dict(output=output.name, fps=24, frames=aligned_frames(frames), seed=seed, reserve_gib=reserve_gib(),
                ref_mmap=_read_only_ref(mode), fl_mmap=_read_only_fl(config),
                elapsed_seconds=round(time.monotonic()-start, 2), graph=graph, reference_media=media, **identity, **config)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(json.dumps(validate_local(), ensure_ascii=False, indent=2))
    elif len(sys.argv) == 3 and sys.argv[1] in ("check", "render"):
        asyncio.run(_worker(Path(sys.argv[2]), sys.argv[1] == "check"))
    else:
        raise SystemExit("Run without arguments to validate the local H3 graph.")
