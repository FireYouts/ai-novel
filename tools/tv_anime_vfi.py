"""Fill short, reviewed gaps in one H3 take with the installed RIFE 4.7 video model."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def render(source, target, width, height, sequence, *, scale=1):
    if __package__:
        from . import tv_anime_h3 as h3
    else:
        import tv_anime_h3 as h3
    root = Path(os.environ.get("TV_ANIME_COMFY_DIR", h3.COMFY)).resolve()
    exe = Path(os.environ.get("TV_ANIME_COMFY_PYTHON", root.parent / "python/python.exe")).resolve()
    extension = root / "custom_nodes/comfyui-frame-interpolation"
    weights = extension / "ckpts/rife/rife47.pth"
    arch = extension / "vfi_models/rife/rife_arch.py"
    hashes = {}
    for path in (weights, arch):
        with path.open("rb") as handle:
            hashes[path.name] = hashlib.file_digest(handle, "sha256").hexdigest()
    with tempfile.TemporaryDirectory(prefix="tv-vfi-") as tmp:
        spec = Path(tmp) / "vfi.json"
        spec.write_text(json.dumps(dict(root=str(root), extension=str(extension), weights=str(weights),
                                        source=str(source.resolve()), target=str(target.resolve()),
                                        width=width, height=height, scale=scale, sequence=sequence)), encoding="utf8")
        worker = subprocess.run([str(exe), "-B", "-X", "utf8", str(Path(__file__).resolve()), str(spec)],
                                cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                env=dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1"))
        if worker.returncode:
            raise RuntimeError(worker.stdout.decode("utf8", errors="replace")[-1700:])
    return dict(method="RIFE 4.7", hashes=hashes, fps=24, scale=scale,
                bridges=sum(isinstance(k, list) for k in sequence), ensemble=True)


def _worker(job):
    sys.path[:0] = [job["root"], job["extension"]]
    import torch
    from comfy.model_management import get_torch_device
    from vfi_models.rife.rife_arch import IFNet

    device = get_torch_device()
    model = IFNet(arch_ver="4.7")
    model.load_state_dict(torch.load(job["weights"], map_location="cpu", weights_only=True))
    model.eval().to(device)
    w, h = job["width"], job["height"]
    size = w * h * 3
    seq = job["sequence"]
    cmd = ["ffmpeg", "-v", "error", "-xerror", "-nostdin", "-n"]
    reader_cmd = [*cmd, "-i", job["source"], "-an", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]
    writer_cmd = [*cmd, "-f", "rawvideo", "-s", f"{w}x{h}", "-r", "24", "-pix_fmt", "rgb24",
                  "-i", "-", "-i", job["source"], "-map", "0:v", "-map", "1:a", "-c:a", "copy",
                  "-c:v", "libx264", "-crf", "10", "-pix_fmt", "yuv420p", "-movflags", "+faststart", job["target"]]
    # The parent is fully decoded. Cache only frames which have outstanding references.
    needed = {}
    for i, k in enumerate(seq):
        for source in ([k] if isinstance(k, int) else k[:2]):
            needed[source] = i
    def tensor(data):
        return (torch.frombuffer(bytearray(data), dtype=torch.uint8).view(h, w, 3).permute(2, 0, 1)
                .unsqueeze(0).to(device=device, dtype=torch.float32) / 255)

    with torch.inference_mode(), subprocess.Popen(reader_cmd, stdout=subprocess.PIPE) as reader, \
            subprocess.Popen(writer_cmd, stdin=subprocess.PIPE) as writer:
        cache = {}
        cursor = 0
        for i, k in enumerate(seq):
            end = k if isinstance(k, int) else k[1]
            while cursor <= end:
                raw = reader.stdout.read(size)
                if len(raw) != size:
                    raise ValueError("H3 video ended early")
                if cursor in needed:
                    cache[cursor] = raw
                cursor += 1
            if isinstance(k, int):
                writer.stdin.write(cache[k])
            else:
                a, b, n, d = k
                output = model(tensor(cache[a]), tensor(cache[b]), timestep=n/d,
                               scale_list=[int(s / job['scale']) for s in (8, 4, 2, 1)],
                               training=False, fastmode=True, ensemble=True)
                frame = output[0].clamp(0, 1).mul(255).round().to(torch.uint8).permute(1, 2, 0).cpu().numpy()
                writer.stdin.write(frame.tobytes())
            cache = {num: data for num, data in cache.items() if needed[num] > i}
        while reader.stdout.read(size):
            pass
        writer.stdin.close()
        if reader.wait() or writer.wait():
            raise RuntimeError("RIFE video transcode failed")


if __name__ == "__main__":
    _worker(json.loads(Path(sys.argv[1]).read_text(encoding="utf8")))
