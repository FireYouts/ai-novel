"""D: one offline Wan 2.2 TI2V-5B first-image test. Run as a separate process."""
import argparse
import asyncio
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


TASK = Path(__file__).resolve().parents[1]
SOURCE = TASK.parent / "t-20261217-142948-ecf08dae/inputs"
STILL = SOURCE / "keys/C0.png"
SHOT = SOURCE / "h3/scold.json"
OUT = TASK / "inputs/D.mp4"
REPORT = OUT.with_suffix(".json")
AKI = Path("E:/ComfyUI-aki-v1/ComfyUI-aki-v1.7")
COMFY = AKI / "ComfyUI"
TEMPLATE = AKI / "python/Lib/site-packages/comfyui_workflow_templates_json/templates/video_wan2_2_5B_ti2v.json"
WEIGHTS = {
    "diffusion_models": "wan2.2_ti2v_5B_fp16.safetensors",
    "text_encoders": "umt5_xxl_fp8_e4m3fn_scaled.safetensors",
    "vae": "wan2.2_vae.safetensors",
}
W, H, FRAMES, FPS = 1280, 704, 93, 24
RESERVE_GIB = 3.0


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def node(kind, **inputs):
    return {"class_type": kind, "inputs": inputs}


def plan():
    from PIL import Image

    shot = json.loads(SHOT.read_text(encoding="utf8"))
    prompt = shot["graph"]["7"]["inputs"]["prompt"]
    head = "integrated_multimodal_description: [Shot 1] "
    positive = prompt.split(head, 1)[1].split("\noverall_soundscape:", 1)[0].strip()
    if shot["plan"][0] != STILL.stem or shot["plan"][4] not in positive or shot["seed"] != 623331:
        raise ValueError("Unexpected source shot, dialogue or seed")
    if sha256(STILL) != "14917a29e1fafb5b03868e6c27135e456eecf5f9820dd0b7de390227f4e79c24":
        raise ValueError("C0.png has changed")
    with Image.open(STILL) as im:
        size = im.size
        im.verify()

    # Keep the exact negative prompt and sampling parameters from the installed Comfy-Org graph.
    template = json.loads(TEMPLATE.read_text(encoding="utf8"))
    values = {n["id"]: n["widgets_values"] for n in template["nodes"] if "widgets_values" in n}
    if (values[55] != [W, H, 121, 1] or values[57][0] != FPS or values[48] != [8]
            or values[3][2:] != [20, 5, "uni_pc", "simple", 1]
            or [values[k][0] for k in (37, 38, 39)] != list(WEIGHTS.values())):
        raise ValueError("Unexpected installed Wan 2.2 5B template")
    steps, cfg, sampler, scheduler, denoise = values[3][2:]
    graph = {
        "37": node("UNETLoader", unet_name=values[37][0], weight_dtype="default"),
        "38": node("CLIPLoader", clip_name=values[38][0], type="wan", device="default"),
        "39": node("VAELoader", vae_name=values[39][0]),
        "48": node("ModelSamplingSD3", model=["37", 0], shift=values[48][0]),
        "56": node("LoadImage", image=STILL.name),
        "55": node("Wan22ImageToVideoLatent", vae=["39", 0], start_image=["56", 0],
                   width=W, height=H, length=FRAMES, batch_size=1),
        "6": node("CLIPTextEncode", clip=["38", 0], text=positive),
        "7": node("CLIPTextEncode", clip=["38", 0], text=values[7][0]),
        "3": node("KSampler", model=["48", 0], positive=["6", 0], negative=["7", 0],
                  latent_image=["55", 0], seed=shot["seed"], steps=steps, cfg=cfg,
                  sampler_name=sampler, scheduler=scheduler, denoise=denoise),
        # Two horizontal tiles with 128 px overlap. All 24 latent timesteps stay together.
        "8": node("VAEDecodeTiled", samples=["3", 0], vae=["39", 0], tile_size=704,
                  overlap=128, temporal_size=96, temporal_overlap=8),
        "57": node("CreateVideo", images=["8", 0], fps=float(FPS)),
        "58": node("SaveVideo", video=["57", 0], filename_prefix="D", format="mp4",
                   **{"format.codec": "h264"}),
    }
    return dict(
        output=OUT.name, width=W, height=H, frames=FRAMES, fps=FPS, seconds=FRAMES / FPS,
        audio=False, mode="Wan2.2-TI2V-5B I2V", seed=shot["seed"], sampler=sampler, steps=steps,
        source=dict(image=STILL.relative_to(TASK.parent).as_posix(), image_sha256=sha256(STILL),
                    image_size=size, resize="Wan22ImageToVideoLatent center crop, bilinear",
                    prompt=SHOT.relative_to(TASK.parent).as_posix(), prompt_sha256=sha256(SHOT),
                    field="graph.7.inputs.prompt / integrated_multimodal_description / Shot 1",
                    original_frames=shot["frames"], original_fps=shot["fps"]),
        template=dict(url="https://github.com/Comfy-Org/workflow_templates/blob/main/templates/" + TEMPLATE.name,
                      local_sha256=sha256(TEMPLATE), default_frames=values[55][2]),
        model_bytes={f: (COMFY / "models" / d / f).stat().st_size for d, f in WEIGHTS.items()},
        reserve_gib=RESERVE_GIB, graph=graph,
    )


async def execute(work, report, run):
    # Comfy's CLI options, input directory and mapping hook live only in this process.
    os.chdir(COMFY)
    sys.path.insert(0, str(COMFY))
    if not run:
        os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
        # This bundled Triton probes the GPU driver at import, even in CPU mode.
        sys.modules["triton"] = None
    import torch
    from comfy.cli_args import args
    args.cpu = not run
    args.disable_dynamic_vram = args.disable_pinned_memory = args.disable_metadata = True
    args.disable_mmap = False
    args.reserve_vram = RESERVE_GIB
    if run:
        from comfy_aimdo import control
        if not control.init():
            raise RuntimeError("ComfyUI read-only model mapping is unavailable")
    import nodes
    import execution
    import folder_paths
    from comfyui_version import __version__
    if not Path(nodes.__file__).samefile(COMFY / "nodes.py"):
        raise RuntimeError("Wrong ComfyUI installation")
    folder_paths.set_input_directory(str(STILL.parent))
    folder_paths.set_output_directory(str(work))
    folder_paths.set_temp_directory(str(work))
    for name in ("nodes_wan", "nodes_model_advanced", "nodes_video"):
        if not await nodes.load_custom_node(str(COMFY / "comfy_extras" / (name + ".py")),
                                            module_parent="comfy_extras"):
            raise RuntimeError(f"Cannot load {name}")
    paths = set()
    for folder, name in WEIGHTS.items():
        path = Path(folder_paths.get_full_path_or_raise(folder, name)).resolve()
        if not path.samefile(COMFY / "models" / folder / name):
            raise ValueError(f"Unexpected model path {path}")
        paths.add(path)
    graph = report["graph"]
    valid, error, outputs, details = await execution.validate_prompt("wan-D", graph, None)
    if not valid or details or set(outputs) != {"58"}:
        raise RuntimeError(f"Invalid graph: {error}, {details}, {outputs}")
    print(f"ComfyUI {__version__}: graph valid", flush=True)
    if not run:
        return
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA required for the Wan trial")
    import comfy.storage
    import comfy.utils
    default_load = comfy.utils.load_torch_file
    mapped = []

    def load(ckpt, safe_load=False, device=None, return_metadata=False):
        # Avoid Windows copy-on-write commit for these three unmodified safetensors.
        if Path(ckpt).resolve() in paths and (device is None or torch.device(device).type == "cpu"):
            print(f"Read-only mmap: {Path(ckpt).name}", flush=True)
            tensors, metadata = comfy.utils.load_safetensors(ckpt)
            comfy.storage.annotate_state_dict(tensors, ckpt)
            mapped.append(Path(ckpt).name)
            return (tensors, metadata) if return_metadata else tensors
        return default_load(ckpt, safe_load=safe_load, device=device, return_metadata=return_metadata)

    server = SimpleNamespace(client_id=None, sockets_metadata={}, send_sync=lambda *a: None)
    runner = execution.PromptExecutor(server, execution.CacheType.NONE,
                                      cache_args={"ram": 0, "ram_inactive": 0})
    with patch.object(comfy.utils, "load_torch_file", load):
        await runner.execute_async(graph, "wan-D", execute_outputs=outputs)
    if not runner.success:
        raise RuntimeError(str(runner.status_messages[-1])[:2500])
    report.update(comfyui=__version__, torch=str(torch.__version__), gpu=torch.cuda.get_device_name(),
                  mmap=mapped, peak_allocated_bytes=torch.cuda.max_memory_allocated(),
                  peak_reserved_bytes=torch.cuda.max_memory_reserved())


def publish(work, report, start):
    movie, = work.glob("D_*.mp4")
    streams = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-count_frames", "-show_entries",
        "stream=codec_type,codec_name,width,height,avg_frame_rate,nb_read_frames,duration",
        "-of", "json", str(movie),
    ]))["streams"]
    stream, = streams
    if (stream["codec_type"] != "video" or stream["codec_name"] != "h264"
            or (stream["width"], stream["height"]) != (W, H)
            or Fraction(stream["avg_frame_rate"]) != FPS or int(stream["nb_read_frames"]) != FRAMES
            or abs(float(stream["duration"]) - FRAMES / FPS) > .001):
        raise ValueError(f"Unexpected video stream {stream}")
    report.update(stream=stream, sha256=sha256(movie), elapsed_seconds=round(time.monotonic() - start, 2))
    record = work / "D.json"
    record.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    OUT.parent.mkdir(exist_ok=True)
    # Same-volume Windows renames keep incomplete or failed encodes out of inputs/.
    movie.rename(OUT)
    record.rename(REPORT)
    print(f"{OUT}  {report['elapsed_seconds']}s  SHA256 {report['sha256']}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--plan", action="store_true", help="Static check only (default)")
    mode.add_argument("--validate", action="store_true", help="CPU-only ComfyUI graph validation")
    mode.add_argument("--run", action="store_true", help="Validate, sample and decode exactly one shot")
    opts = parser.parse_args()
    start = time.monotonic()
    report = plan()
    if not (opts.run or opts.validate):
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return
    if not Path(sys.executable).samefile(AKI / "python/python.exe"):
        raise RuntimeError("Use the bundled Python interpreter")
    if opts.run and (OUT.exists() or REPORT.exists() or not shutil.which("ffprobe")):
        raise RuntimeError("Check ffprobe and ensure D.mp4 and D.json do not already exist")
    base = Path(os.environ.get("TEMP", "")).resolve()
    if base.drive.upper() != "E:" or not base.is_dir():
        base = Path("E:/tmp")
    with tempfile.TemporaryDirectory(prefix="wan-D-", dir=base) as temp:
        os.environ.update(TEMP=temp, TMP=temp, TMPDIR=temp, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
        work = Path(temp)
        asyncio.run(execute(work, report, opts.run))
        if opts.run:
            publish(work, report, start)


if __name__ == "__main__":
    main()
