"""One local image edit per isolated ComfyUI worker. No server or API nodes."""
from __future__ import annotations

import asyncio
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace


WEIGHTS = {
    "qwen": {"diffusion_models": "qwen_image_2.1_int8_convrot.safetensors",
             "text_encoders": "qwen3vl_8b_int8_convrot.safetensors",
             "vae": "qwen_image_2.1_vae_bf16.safetensors"},
    "klein": {"diffusion_models": "flux-2-klein-9b-fp8.safetensors",
              "text_encoders": "qwen_3_8b_fp8mixed.safetensors",
              "vae": "flux2-vae.safetensors"},
}
EXTRAS = {"qwen": ("nodes_qwen",),
          "klein": ("nodes_flux", "nodes_edit_model", "nodes_custom_sampler")}
STEPS = {"qwen": 25, "klein": 4}
FUN_PATCH = "Qwen-Image-2.1-Fun-Controlnet-Union.safetensors"
MAX_REFERENCES = 15  # TextEncodeQwenImage21 exposes image_1..image_16. The guide is first.


def _weights(model, control=False):
    if not isinstance(model, str) or model not in WEIGHTS:
        raise ValueError("model must be qwen or klein")
    if control:
        if model != "qwen":
            raise ValueError("Fun ControlNet requires Qwen Image 2.1")
        return dict(WEIGHTS[model], model_patches=FUN_PATCH)
    return WEIGHTS[model]


def _extras(model, control):
    return EXTRAS[model] + (("nodes_model_patch",) if control else ())


def _check_header(path):
    with path.open("rb") as fp:
        size = int.from_bytes(fp.read(8), "little")
        if not 0 < size <= 64 * 1024**2:
            raise ValueError("invalid safetensors header length")
        tensors = json.loads(fp.read(size))
    tensors.pop("__metadata__", None)
    if path.name == FUN_PATCH:
        if (tensors.get("control_img_in.weight", {}).get("shape") != [4096, 129]
                or "control_blocks.0.img_mlp.out.weight" not in tensors
                or any(f"control_blocks.{i}.after_proj.weight" not in tensors for i in range(16))):
            raise ValueError("expected a Qwen Image 2.1 Fun ControlNet Union checkpoint")
    end = 0
    for a, b in sorted(t["data_offsets"] for t in tensors.values()):
        if a != end or b < a:
            raise ValueError("invalid safetensors offsets")
        end = b
    if not end or size + 8 + end != path.stat().st_size:
        raise ValueError("empty, truncated or oversized checkpoint")


def doctor(model="qwen", control=False):
    """Static preflight only. No GPU, ComfyUI imports or subprocesses."""
    if __package__:
        from .tv_anime_h3 import COMFY
    else:
        from tv_anime_h3 import COMFY
    weights = _weights(model, control)
    root = Path(os.environ.get("TV_ANIME_COMFY_DIR", COMFY)).resolve()
    python = Path(os.environ.get("TV_ANIME_COMFY_PYTHON", root.parent / "python/python.exe")).resolve()
    paths = [python, root / "nodes.py", root / "execution.py", root / "folder_paths.py", root / "comfy/cli_args.py",
             *(root / "comfy_extras" / (name + ".py") for name in _extras(model, control))]
    files = [root / "models" / folder / name for folder, name in weights.items()]
    missing = [str(p) for p in paths + files if not p.is_file()]
    errors = [f"missing {p}" for p in missing]
    loader = root / "comfy_extras/nodes_model_patch.py"
    if control and loader.is_file() and b"QwenImage21FunControlPatch" not in loader.read_bytes():
        errors.append("The installed nodes_model_patch.py lacks QwenImage21FunControlPatch")
    for path in files:
        if str(path) not in missing:
            try:
                _check_header(path)
            except (OSError, ValueError, KeyError, AttributeError, TypeError) as exc:
                errors.append(f"{path.name}: {exc}")
    return dict(ok=not errors, model=model, models=weights.copy(), steps=STEPS[model],
                python=str(python), comfy=str(root), missing=missing, errors=errors,
                check="files_and_headers_only")


def graph(model, prompt, width, height, seed, control: Path | None = None, strength: float = 0.8,
          mask: Path | None = None, reference_count: int = 0):
    """Optional Qwen image control. White mask pixels indicate regions to regenerate."""
    controlled = control is not None or mask is not None
    weights = _weights(model, controlled)
    if type(reference_count) is not int or not 0 <= reference_count <= MAX_REFERENCES:
        raise ValueError(f"reference_count must be an integer in [0, {MAX_REFERENCES}]")
    if reference_count and model != "qwen":
        raise ValueError("Additional references require Qwen Image 2.1")
    if type(strength) not in (int, float) or not -10 <= strength <= 10:
        raise ValueError("Fun ControlNet strength must be a finite number in [-10, 10]")
    multiple = 32 if model == "qwen" else 16
    if any(type(n) is not int or not multiple <= n <= 16384 or n % multiple for n in (width, height)):
        raise ValueError(f"{model} width and height must be positive multiples of {multiple} up to 16384")
    if type(seed) is not int or not 0 <= seed < 2**64:
        raise ValueError("seed must be an unsigned 64-bit integer")
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("prompt is required")
    nodes = {}

    def add(kind, **inputs):
        key = str(len(nodes) + 1)
        nodes[key] = dict(class_type=kind, inputs=inputs)
        return [key, 0]

    image = add("ImageScale", image=add("LoadImage", image="guide.png"), upscale_method="lanczos",
                width=width, height=height, crop="disabled")
    unet = add("UNETLoader", unet_name=weights["diffusion_models"], weight_dtype="default")
    clip = add("CLIPLoader", clip_name=weights["text_encoders"], device="default",
               type="flux2" if model == "klein" else "qwen_image")
    vae = add("VAELoader", vae_name=weights["vae"])
    if model == "qwen":
        # The first image fixes the output canvas. Leave later references at their
        # own aspect ratios and let the encoder round their dimensions to 32.
        images = {"images.image_1": image}
        for i in range(2, reference_count + 2):
            images[f"images.image_{i}"] = add("LoadImage", image=f"ref_{i}.png")
        pos = add("TextEncodeQwenImage21", clip=clip, vae=vae, prompt=prompt, negative_prompt="",
                  resolution=0, **images)
        # Fun replaces DiT blocks and recomputes the prefix. Keep guide latents in
        # the text/vision conditioning and feed only the target rows to ControlNet.
        sampler_model = add("QwenImage21Cache", model=unet, device="off" if controlled else "auto", dtype="default")
        if controlled:
            patch = add("ModelPatchLoader", name=weights["model_patches"])
            cond = {}
            if control is not None:
                cond["image"] = add("LoadImage", image="control.png")
            if mask is not None:
                cond["mask"] = add("LoadImageMask", image="mask.png", channel="red")
                cond["inpaint_image"] = image
            sampler_model = add("ZImageFunControlnet", model=sampler_model, model_patch=patch, vae=vae,
                                strength=float(strength), start_percent=0., end_percent=1., **cond)
        result = add("KSampler", model=sampler_model, positive=pos, negative=[pos[0], 1], latent_image=[pos[0], 2],
                     seed=seed, steps=STEPS[model], cfg=1., sampler_name="euler", scheduler="simple", denoise=1.)
    else:
        text = add("CLIPTextEncode", clip=clip, text=prompt)
        latent = add("VAEEncode", pixels=image, vae=vae)
        pos = add("ReferenceLatent", conditioning=text, latent=latent)
        guider = add("BasicGuider", model=unet, conditioning=pos)
        result = add("SamplerCustomAdvanced", guider=guider, noise=add("RandomNoise", noise_seed=seed),
                     sampler=add("KSamplerSelect", sampler_name="euler"),
                     sigmas=add("Flux2Scheduler", steps=STEPS[model], width=width, height=height),
                     latent_image=add("EmptyFlux2LatentImage", width=width, height=height, batch_size=1))
    add("SaveImage", images=add("VAEDecode", samples=result, vae=vae), filename_prefix="ink")
    return nodes


async def _worker(work):
    """Runs only in Comfy's interpreter. Rebuild the allowlisted graph from scalar job inputs."""
    root = Path.cwd()
    job = json.loads((work / "job.json").read_text(encoding="utf8"))
    plan = graph(**job)
    sys.path.insert(0, str(root))
    from comfy.cli_args import args
    args.offline = args.disable_partner_nodes = args.disable_all_custom_nodes = True
    args.disable_dynamic_vram = args.disable_metadata = args.disable_pinned_memory = True
    args.disable_async_offload = args.disable_cuda_malloc = True
    controlled = job.get("control") is not None or job.get("mask") is not None
    # With the extra 7.55 GB patch, leave room for the uncached reference and
    # VAE activations. Avoid Windows paging the compute buffers to shared RAM.
    args.reserve_vram = 4.0 if controlled else 2.0
    import folder_paths
    folder_paths.set_input_directory(str(work))
    folder_paths.set_output_directory(str(work))
    folder_paths.set_temp_directory(str(work))
    folder_paths.set_user_directory(str(work))
    import nodes
    import execution
    import comfy.utils
    import torch
    if not torch.cuda.is_available() or not Path(nodes.__file__).samefile(root / "nodes.py"):
        raise RuntimeError("Ink requires CUDA and the configured local ComfyUI")
    for name in _extras(job["model"], controlled):
        if not await nodes.load_custom_node(str(root / "comfy_extras" / (name + ".py")),
                                            module_parent="comfy_extras"):
            raise RuntimeError(f"Failed to load {name}")
    for folder, name in _weights(job["model"], controlled).items():
        actual = folder_paths.get_full_path_or_raise(folder, name)
        if not (root / "models" / folder / name).samefile(actual):
            raise RuntimeError(f"Model search path mismatch: {actual}")
    valid, error, outputs, details = await execution.validate_prompt("ink", plan, None)
    if not valid:
        raise RuntimeError(f"{error}: {details}")
    def progress(current, total, _preview=None, **_):
        # Keep the isolated worker observable even when its console is captured.
        (work/"progress.txt").write_text(f"{current}/{total}", encoding="ascii")

    comfy.utils.set_progress_bar_global_hook(progress)
    server = SimpleNamespace(client_id=None, sockets_metadata={}, send_sync=lambda *a: None)
    runner = execution.PromptExecutor(server, execution.CacheType.NONE, cache_args={"ram": 0, "ram_inactive": 0})
    await runner.execute_async(plan, "ink", execute_outputs=outputs)
    if not runner.success:
        raise RuntimeError(str(runner.status_messages[-1])[:1600])


@contextmanager
def _exclusive():
    """Serialize this backend across processes. Never queue work on someone else's server."""
    path = Path(tempfile.gettempdir()) / "tv-anime-ink.lock"
    flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_TEMPORARY", 0)
    with os.fdopen(os.open(path, flags, 0o600), "r+b") as lock:
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError("Another ink generation is already running") from exc
        yield


def _launch(state, work, job):
    (work / "job.json").write_text(json.dumps(job, ensure_ascii=False), encoding="utf8")
    env = dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TEMP=str(work), TMP=str(work))
    cmd = [state["python"], "-B", "-u", "-X", "utf8", str(Path(__file__).resolve()), "--worker", str(work)]
    proc = subprocess.run(cmd, cwd=state["comfy"], env=env, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf8", errors="replace")
    if proc.returncode:
        raise RuntimeError(f"Ink worker exited {proc.returncode}: {proc.stdout[-5000:]}")


def generate(guide: Path, dest: Path, model: str, prompt: str, width: int, height: int, seed: int,
             control: Path | None = None, strength: float = 0.8, mask: Path | None = None,
             references=()):
    """Run one isolated local edit and return the graph and all image hashes.

    Qwen accepts a precomputed edge PNG and/or a regeneration mask PNG. The
    red channel (white = regenerate) conditions the model. Composite the
    result separately when unmasked pixels must remain identical.
    For Qwen, pass an ordered tuple or list of additional PNG paths.
    The guide is <image1>, followed by <image2>, <image3>, ... in that order.
    """
    from PIL import Image
    guide, dest = Path(guide), Path(dest)
    if dest.suffix.lower() != ".png":
        raise ValueError("Expected a .png destination")
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(dest)
    job = dict(model=model, prompt=prompt, width=width, height=height, seed=seed)
    if not isinstance(references, (list, tuple)) or any(
            not isinstance(p, (str, os.PathLike)) or not str(p).strip() for p in references):
        raise ValueError("references must be a tuple or list of PNG paths")
    if references:
        job["reference_count"] = len(references)
    extras = {k: Path(p) for k, p in (("control", control), ("mask", mask)) if p is not None}
    if extras:
        job.update(strength=strength, **{k: k + ".png" for k in extras})
    plan = graph(**job)
    refs = {f"ref_{i}": Path(p) for i, p in enumerate(references, 2)}
    for path in refs.values():
        if not path.is_file():
            raise FileNotFoundError(path)
    state = doctor(model, control=True) if extras else doctor(model)
    if not state["ok"]:
        raise RuntimeError("\n".join(state["errors"]))
    start = time.monotonic()
    with _exclusive(), tempfile.TemporaryDirectory(prefix="tv-anime-ink-") as tmp:
        work = Path(tmp)
        hashes = {}
        for role, path in {"guide": guide, **extras, **refs}.items():
            source = work / (role + ".png")
            shutil.copyfile(path, source)
            with Image.open(source) as image:
                if image.format != "PNG" or image.n_frames != 1:
                    raise ValueError(f"Expected a single PNG for {role}")
                image.load()
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            if role in refs:
                hashes.setdefault("references_sha256", []).append(digest)
            else:
                key = "input" if role == "guide" else role
                hashes[key + "_sha256"] = digest
        _launch(state, work, job)
        results = list(work.glob("ink_*.png"))
        if len(results) != 1:
            raise RuntimeError("Expected one ink output")
        with Image.open(results[0]) as image:
            if image.format != "PNG" or image.n_frames != 1 or image.size != (width, height):
                raise RuntimeError("Unexpected ink format or canvas size")
            image.load()
        data = results[0].read_bytes()
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as fp:
            fp.write(data)
    return dict(output=dest.name, model=model, steps=STEPS[model], seed=seed, width=width, height=height,
                graph=plan, sha256=hashlib.sha256(data).hexdigest(),
                seconds=round(time.monotonic() - start, 2), **hashes)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        asyncio.run(_worker(Path(sys.argv[2])))
    else:
        print(json.dumps(doctor(*sys.argv[1:]), ensure_ascii=False, indent=2))
