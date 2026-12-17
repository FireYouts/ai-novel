"""Offline full-frame C and D passes. Run with the local ComfyUI Python and -B.

Usage: python -B infer_cd.py C D [--cache E:/AI/AnimeUpscaleCache]
Place the verified .pth files in the cache first, extracting only the C weight
from the named archive member. Never load arbitrary code from the model archives.
"""
import argparse
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import subprocess as sp
import time

import cv2
import numpy as np
from spandrel import ModelLoader
import torch
from torch import nn

TASK = Path(__file__).resolve().parents[1]
SOURCE = TASK.parent / "t-20261217-051727-bdc02b02/exports/v001/film.mp4"
SOURCE_HASH = "559764ce1d40a31e5182659669d5df68071aa306f02139502f651e83f9393a34"
MODELS = {
    "C": {
        "name": "Real-CUGAN up2x-latest-conservative", "native_scale": 2,
        "url": "https://github.com/bilibili/ailab/releases/download/Real-CUGAN/updated_weights.zip",
        "archive_sha256": "99a8ce2e4a6ce0548668879f148b3db3e143201d3df42c825a4143490396da53",
        "member": "updated_weights/up2x-latest-conservative.pth",
        "weights_sha256": "6cfe3b23687915d08ba96010f25198d9cfe8a683aa4131f1acf7eaa58ee1de93",
        "architecture": "Spandrel RealCUGAN UpCunet2x, alpha=1.0", "resample": None,
    },
    "D": {
        "name": "Real-ESRGAN realesr-animevideov3", "native_scale": 4,
        "url": "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesr-animevideov3.pth",
        "member": "realesr-animevideov3.pth",
        "weights_sha256": "b8a8376811077954d82ca3fcf476f1ac3da3e8a68a4f4d71363008000a18b75d",
        "architecture": "SRVGGNetCompact, num_feat=64, num_conv=16, prelu, upscale=4",
        "reference": "https://github.com/xinntao/Real-ESRGAN/blob/v0.3.0/realesrgan/archs/srvgg_arch.py",
        "resample": "4096x2304 RGB16 to 2048x1152 RGB16 with cv2.INTER_LANCZOS4",
    },
}
DECODE = "scale=iw:ih:flags=bicubic:in_color_matrix=bt709:in_range=tv:out_range=full,format=rgb48le"
ENCODE = "scale=iw:ih:out_color_matrix=bt709:in_range=full:out_range=tv,format=yuv420p"
VIDEO = ["-c:v", "libx264", "-crf", "13", "-preset", "medium", "-pix_fmt", "yuv420p",
         "-colorspace", "bt709", "-color_trc", "iec61966-2-1", "-color_primaries", "bt709",
         "-color_range", "tv", "-movflags", "+faststart"]
TAGS = ["-map", "0", "-c", "copy", "-bsf:v",
        "h264_metadata=colour_primaries=1:transfer_characteristics=13:matrix_coefficients=1",
        "-color_primaries", "bt709", "-color_trc", "iec61966-2-1",
        "-colorspace", "bt709", "-movflags", "+faststart"]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audio_hash(path):
    return hashlib.sha256(sp.check_output(["ffmpeg", "-v", "error", "-i", path, "-map",
                           "0:a:0", "-c:a", "copy", "-f", "adts", "-"])).hexdigest()


def inspect_media(path):
    fields = ("codec_name,width,height,pix_fmt,color_range,color_space,color_transfer,color_primaries,"
              "avg_frame_rate,nb_read_frames,sample_rate,channels,duration,start_time")
    return json.loads(sp.check_output(["ffprobe", "-v", "error", "-count_frames", "-show_entries",
                                       "stream=" + fields, "-of", "json", path]))["streams"]


def pixel_hash(path):
    return sp.check_output(["ffmpeg", "-v", "error", "-xerror", "-i", path, "-map", "0:v:0",
                            "-pix_fmt", "yuv420p", "-f", "hash", "-hash", "sha256", "-"]).decode().strip()


def tag_video(path):
    # Some FFmpeg builds drop transfer and primary tags during RGB-to-YUV conversion.
    tagged = TASK / "results" / (path.stem + "-tag.mp4")
    sp.run(["ffmpeg", "-v", "error", "-n", "-i", path, *TAGS, tagged], check=True)
    before = pixel_hash(path)
    assert before == pixel_hash(tagged) and audio_hash(tagged) == audio_hash(SOURCE)
    video, _ = inspect_media(tagged)
    assert (video["color_primaries"], video["color_transfer"], video["color_space"]) == (
        "bt709", "iec61966-2-1", "bt709")
    tagged.replace(path)
    return before


class AnimeVideoV3(nn.Module):
    """Specialization of the published SRVGGNetCompact architecture."""
    def __init__(self):
        super().__init__()
        layers = []
        for index in range(17):
            layers.extend([nn.Conv2d(64 if index else 3, 64, 3, padding=1), nn.PReLU(64)])
        self.body = nn.Sequential(*layers, nn.Conv2d(64, 48, 3, padding=1))

    def forward(self, rgb):
        detail = nn.functional.pixel_shuffle(self.body(rgb), 4)
        return detail + nn.functional.interpolate(rgb, scale_factor=4, mode="nearest")


def load_model(variant, cache):
    spec = MODELS[variant]
    path = cache / Path(spec["member"]).name
    if digest(path) != spec["weights_sha256"]:
        raise ValueError("Unexpected model checksum")
    weights = torch.load(path, map_location="cpu", weights_only=True)
    if variant == "C":
        model = ModelLoader().load_from_state_dict(weights)
        assert model.architecture.id == "RealCUGAN" and model.scale == 2
    else:
        model = AnimeVideoV3()
        model.load_state_dict(weights["params"], strict=True)
    return model.eval().cuda().half()


def process(data, model, scale):
    pixels = np.frombuffer(data, dtype="<u2").copy().reshape(1, 576, 1024, 3)
    rgb = torch.from_numpy(pixels).permute(0, 3, 1, 2).cuda().float().div_(65535)
    y = model(rgb.half())
    assert y.shape == (1, 3, 576 * scale, 1024 * scale)
    out = y[0].permute(1, 2, 0).float().clamp_(0, 1).mul_(65535).round_()
    array = out.to(torch.uint16).contiguous().cpu().numpy()
    if scale == 4:
        array = cv2.resize(array, (2048, 1152), interpolation=cv2.INTER_LANCZOS4)
    return array


@torch.inference_mode()
def render(variant, cache):
    out = TASK / "exports" / (variant + ".mp4")
    log = TASK / "results" / (variant + ".json")
    if out.exists() or log.exists():
        raise FileExistsError(f"Preserve existing {variant} outputs")
    if digest(SOURCE) != SOURCE_HASH:
        raise ValueError("Source changed")
    spec = MODELS[variant]
    model = load_model(variant, cache)
    ff = ["ffmpeg", "-nostdin", "-v", "error", "-xerror"]
    read = ff + ["-i", SOURCE, "-an", "-vf", DECODE, "-fps_mode", "passthrough",
                 "-f", "rawvideo", "-pix_fmt", "rgb48le", "pipe:1"]
    write = ff + ["-n", "-f", "rawvideo", "-pix_fmt", "rgb48le", "-s", "2048x1152",
                  "-framerate", "24", "-i", "pipe:0", "-i", SOURCE, "-map", "0:v:0",
                  "-map", "1:a:0", "-c:a", "copy", "-vf", ENCODE, *VIDEO, out]
    start = time.monotonic()
    frame_bytes = 1024 * 576 * 6
    with sp.Popen(read, stdout=sp.PIPE) as src, sp.Popen(write, stdin=sp.PIPE) as dest:
        for i in range(248):
            raw = src.stdout.read(frame_bytes)
            if len(raw) != frame_bytes:
                raise RuntimeError(f"Short frame {i}")
            dest.stdin.write(process(raw, model, spec["native_scale"]).data)
            if i % 40 == 0:
                print(variant, i + 1, round(time.monotonic() - start, 2), flush=True)
        if src.stdout.read(1):
            raise RuntimeError("Extra frames")
    if src.returncode or dest.returncode:
        raise RuntimeError("FFmpeg decode or encode error")
    seconds = round(time.monotonic() - start, 2)
    pixels = tag_video(out)
    video, audio = inspect_media(out)
    assert (video["width"], video["height"], video["avg_frame_rate"], video["nb_read_frames"]) == (
        2048, 1152, "24/1", "248")
    assert (video["codec_name"], video["pix_fmt"], video["color_space"]) == ("h264", "yuv420p", "bt709")
    assert audio["sample_rate"] == "48000" and audio["channels"] == 2
    for stream in (audio, video):
        assert float(stream["start_time"]) == 0 and abs(float(stream["duration"]) - 248/24) < .001
    sound = audio_hash(out)
    assert sound == audio_hash(SOURCE)
    report = dict(source=SOURCE.relative_to(TASK.parent).as_posix(), input_sha256=SOURCE_HASH,
                  model=spec, device=torch.cuda.get_device_name(), precision="fp16", batch_size=1,
                  tiled=False, temporal_filter=False, frames_processed=248, seconds=seconds,
                  torch=torch.__version__, cuda=torch.version.cuda, spandrel=version("spandrel"),
                  numpy=np.__version__, opencv=cv2.__version__,
                  ffmpeg=sp.check_output(["ffmpeg", "-version"]).decode().splitlines()[0],
                  input_filter=DECODE, output_filter=ENCODE, video_options=VIDEO,
                  metadata_remux_options=TAGS, verified_decoded_yuv_hash=pixels,
                  streams=[video, audio], sha256=digest(out), aac_sha256=sound, audio_copy_verified=True)
    with log.open("x", encoding="utf-8") as fp:
        json.dump(report, fp, ensure_ascii=False, indent=2)
        fp.write("\n")
    print(variant, seconds, "s", out.stat().st_size, "bytes", report["sha256"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("variants", nargs="+", choices=list(MODELS))
    parser.add_argument("--cache", type=Path, default=Path("E:/AI/AnimeUpscaleCache"))
    args = parser.parse_args()
    for choice in args.variants:
        render(choice, args.cache)
