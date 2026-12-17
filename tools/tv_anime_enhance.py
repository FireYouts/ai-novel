"""Offline 2x plates for a 24 fps TV master. Only the anime worker imports Torch."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile
import time


SHA256 = "b8a8376811077954d82ca3fcf476f1ac3da3e8a68a4f4d71363008000a18b75d"
ARTEMIS = "tvai_up=model=alq-13:scale=2:device=0:vram=0.65:instances=1:download=0"
DECODE = "scale=iw:ih:flags=bicubic:in_color_matrix=bt709:in_range=tv:out_range=full,format=rgb48le"
ENCODE = "scale=iw:ih:out_color_matrix=bt709:in_range=full:out_range=tv,format=yuv420p"
FF = ["-nostdin", "-v", "error", "-xerror", "-n"]


def doctor(kind="anime"):
    """Check local prerequisites without loading the model or starting a GPU job."""
    missing = [name for name in ("ffmpeg", "ffprobe") if not shutil.which(name)]
    report = dict(kind=kind, scale=2, missing=missing)
    if kind == "anime":
        if __package__:
            from .tv_anime_h3 import COMFY
        else:
            from tv_anime_h3 import COMFY
        root = Path(os.environ.get("TV_ANIME_COMFY_DIR", COMFY)).resolve()
        exe = Path(os.environ.get("TV_ANIME_COMFY_PYTHON", root.parent / "python/python.exe")).resolve()
        cache = Path(os.environ.get("TV_ANIME_UPSCALE_CACHE", "E:/AI/AnimeUpscaleCache"))
        weights = (cache / "realesr-animevideov3.pth").resolve()
        report.update(model="Real-ESRGAN AnimeVideo-v3", version="v0.2.5.0", native_scale=4,
                      python=str(exe), weights=str(weights), weights_sha256=SHA256)
        if not weights.is_file():
            missing.append(str(weights))
        elif hashlib.sha256(weights.read_bytes()).hexdigest() != SHA256:
            missing.append(f"SHA256 mismatch: {weights}")
        if not exe.is_file():
            missing.append(str(exe))
        else:
            probe = ("import importlib.util as u; "
                     "print(' '.join(m for m in ('torch','numpy','cv2') if not u.find_spec(m)))")
            try:
                missing.extend(sp.check_output([exe, "-B", "-c", probe], timeout=15).decode().split())
            except (OSError, sp.SubprocessError) as exc:
                missing.append(str(exc))
    elif kind == "topaz":
        app = Path(os.environ.get("WIND_TOPAZ_APP", "E:/Tool/TopazVideo"))
        meta = Path(os.environ.get("WIND_TOPAZ_META", "C:/ProgramData/Topaz Labs LLC/Topaz Video AI/models"))
        data = Path(os.environ.get("WIND_TOPAZ_DATA", app / "Topaz models"))
        exe = app / "ffmpeg.exe"
        report.update(model="Topaz Artemis LQ", version="alq-13", native_scale=2,
                      reference_app="Topaz Video AI 5.3.1", executable=str(exe), meta=str(meta), data=str(data))
        missing.extend(str(p) for p in (exe, meta / "alq-13.json") if not p.is_file())
        if not any(p.is_file() for p in data.glob("alq-v13-*-2x-*.tz")):
            missing.append(str(data / "alq-v13-*-2x-*.tz"))
    else:
        raise ValueError("kind must be anime or topaz")
    return dict(report, ok=not missing)


def _encoder(source, target, w, h, fmt):
    return ["ffmpeg", *FF, "-f", "rawvideo", "-pix_fmt", fmt, "-s", f"{2*w}x{2*h}",
            "-framerate", "24", "-i", "pipe:0", "-i", source, "-map", "0:v:0", "-map", "1:a:0",
            "-c:a", "copy", *(["-vf", ENCODE] if fmt == "rgb48le" else []),
            "-c:v", "libx264", "-crf", "13", "-preset", "medium", "-pix_fmt", "yuv420p",
            "-colorspace", "bt709", "-color_trc", "iec61966-2-1", "-color_primaries", "bt709",
            "-color_range", "tv", "-bsf:v",
            "h264_metadata=colour_primaries=1:transfer_characteristics=13:matrix_coefficients=1",
            "-movflags", "+faststart", target]


def _topaz(info, source, target, w, h):
    env = dict(os.environ, TVAI_MODEL_DIR=os.path.join(info["meta"], ""),
               TVAI_MODEL_DATA_DIR=os.path.join(info["data"], ""))
    vf = f"{DECODE},{ARTEMIS},format=rgb48le,{ENCODE}"
    cmd = [info["executable"], *FF, "-i", source, "-map", "0:v:0", "-vf", vf,
           "-fps_mode", "passthrough", "-pix_fmt", "yuv420p", "-f", "rawvideo", "pipe:1"]
    with sp.Popen(cmd, env=env, stdout=sp.PIPE) as reader:
        with sp.Popen(_encoder(source, target, w, h, "yuv420p"), stdin=reader.stdout) as writer:
            reader.stdout.close()
    if reader.returncode or writer.returncode:
        raise RuntimeError(f"Topaz / encoder failed ({reader.returncode}, {writer.returncode})")
    return dict(filter=vf, reference_app=info["reference_app"])


def _anime_worker(source, target, weights, w, h):
    import cv2
    import numpy as np
    import torch
    from torch import nn

    class AnimeVideoV3(nn.Module):
        def __init__(self):
            super().__init__()
            layers = []
            for i in range(17):
                layers.extend([nn.Conv2d(64 if i else 3, 64, 3, padding=1), nn.PReLU(64)])
            self.body = nn.Sequential(*layers, nn.Conv2d(64, 48, 3, padding=1))

        def forward(self, rgb):
            detail = nn.functional.pixel_shuffle(self.body(rgb), 4)
            return detail + nn.functional.interpolate(rgb, scale_factor=4, mode="nearest")

    model = AnimeVideoV3()
    model.load_state_dict(torch.load(weights, map_location="cpu", weights_only=True)["params"], strict=True)
    model.eval().cuda().half()
    cmd = ["ffmpeg", *FF, "-i", source, "-map", "0:v:0", "-vf", DECODE, "-fps_mode", "passthrough",
           "-f", "rawvideo", "-pix_fmt", "rgb48le", "pipe:1"]
    size, frames = w * h * 6, 0
    with torch.inference_mode(), sp.Popen(cmd, stdout=sp.PIPE) as reader, \
            sp.Popen(_encoder(source, target, w, h, "rgb48le"), stdin=sp.PIPE) as writer:
        while raw := reader.stdout.read(size):
            if len(raw) != size:
                raise RuntimeError(f"Short RGB frame {frames}")
            pixels = np.frombuffer(raw, dtype="<u2").copy().reshape(1, h, w, 3)
            rgb = torch.from_numpy(pixels).permute(0, 3, 1, 2).cuda().float().div_(65535)
            output = model(rgb.half())[0].permute(1, 2, 0).float().clamp_(0, 1).mul_(65535).round_()
            image = output.to(torch.uint16).contiguous().cpu().numpy()
            writer.stdin.write(cv2.resize(image, (2*w, 2*h), interpolation=cv2.INTER_LANCZOS4).data)
            frames += 1
    if reader.returncode or writer.returncode or not frames:
        raise RuntimeError(f"Decoder / encoder failed ({reader.returncode}, {writer.returncode})")
    return dict(frames_processed=frames, device=torch.cuda.get_device_name(), torch=torch.__version__,
                precision="fp16", tiled=False, opencv=cv2.__version__, resample="RGB16 INTER_LANCZOS4",
                input_filter=DECODE, output_filter=ENCODE, weights_sha256=SHA256)


def enhance(source: Path, dest: Path, kind: str = "anime"):
    """Render to a private file, publishing only a successful encode under a new name."""
    source, dest = Path(source).resolve(strict=True), Path(dest).absolute()
    if os.path.lexists(dest):
        raise FileExistsError(dest)
    info = doctor(kind)
    if not info["ok"]:
        raise RuntimeError(", ".join(info["missing"]))
    probe = sp.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0",
                             "-show_entries", "stream=width,height", "-of", "json", source])
    video = json.loads(probe)["streams"][0]
    w, h = video["width"], video["height"]
    dest.parent.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix="tv-enhance-") as tmp:
        target = Path(tmp) / "plate.mp4"
        if kind == "anime":
            cmd = [info["python"], "-B", "-X", "utf8", Path(__file__).resolve(),
                   source, target, info["weights"], str(w), str(h)]
            details = json.loads(sp.check_output(cmd))
        else:
            details = _topaz(info, source, target, w, h)
        # Windows rename and POSIX link both refuse an intervening destination.
        (os.rename if os.name == "nt" else os.link)(target, dest)
    result = {k: info[k] for k in ("kind", "model", "version", "native_scale", "scale")}
    return dict(result, **details, seconds=round(time.monotonic() - start, 2), width=w*2, height=h*2,
                fps=24, audio="AAC stream copy", video="libx264 CRF 13 medium", temporal_filter=False)


if __name__ == "__main__":
    _, src, out, model_path, width, height = sys.argv
    print(json.dumps(_anime_worker(src, out, model_path, int(width), int(height))))
